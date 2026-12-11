"""Motor de conversão: perfis, nomes de saída e fila de processos ffmpeg."""

from __future__ import annotations

import itertools
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unicodedata
from dataclasses import asdict, dataclass
from pathlib import Path

INPUT_EXTENSIONS = frozenset(
    ".mp4 .m4v .mkv .avi .divx .mov .wmv .flv .webm .mpg .mpeg .vob .ts .mts .m2ts "
    ".3gp .ogv .rm .rmvb .asf .f4v".split()
)

_AAC = ["-c:a", "aac", "-b:a", "160k", "-ac", "2"]
_H264 = ["-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
_EVEN = "scale=trunc(iw/2)*2:trunc(ih/2)*2"


def _limit_height(height: int) -> str:
    return f"scale=-2:'min({height},trunc(ih/2)*2)'"


@dataclass(frozen=True)
class Preset:
    id: str
    label: str
    detail: str
    ext: str
    muxer: str
    video: tuple
    audio: tuple
    filters: str = ""
    extra: tuple = ()


PRESETS = {
    p.id: p
    for p in (
        Preset(
            "corolla", "Corolla 2016", "MP4 · MPEG-4 320×240 · central original", ".mp4", "mp4",
            ("-c:v", "mpeg4", "-vtag", "mp4v", "-b:v", "900k", "-bf", "0"),
            ("-c:a", "aac", "-profile:a", "aac_low", "-b:a", "128k", "-ar", "44100", "-ac", "2"),
            "scale=320:240:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            "pad=320:240:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=25,format=yuv420p",
            ("-brand", "mp42", "-movflags", "+faststart"),
        ),
        Preset("mp4", "MP4", "H.264 + AAC · resolução original", ".mp4", "mp4",
               (*_H264, "-crf", "22"), tuple(_AAC), _EVEN, ("-movflags", "+faststart")),
        Preset("mp4_720", "MP4 720p", "H.264 · até 720p", ".mp4", "mp4",
               (*_H264, "-crf", "22"), tuple(_AAC), _limit_height(720), ("-movflags", "+faststart")),
        Preset("mp4_1080", "MP4 1080p", "H.264 · até 1080p", ".mp4", "mp4",
               (*_H264, "-crf", "21"), tuple(_AAC), _limit_height(1080), ("-movflags", "+faststart")),
        Preset("mkv", "MKV", "H.264 + AAC", ".mkv", "matroska",
               (*_H264, "-crf", "21"), tuple(_AAC), _EVEN),
        Preset("mov", "MOV", "H.264 + AAC", ".mov", "mov",
               (*_H264, "-crf", "22"), tuple(_AAC), _EVEN, ("-movflags", "+faststart")),
        Preset("avi", "AVI", "Xvid + MP3 · aparelhos antigos", ".avi", "avi",
               ("-c:v", "mpeg4", "-vtag", "XVID", "-q:v", "4"),
               ("-c:a", "libmp3lame", "-b:a", "160k", "-ac", "2"), _EVEN + ",format=yuv420p"),
        Preset("webm", "WebM", "VP9 + Opus · mais lento", ".webm", "webm",
               ("-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1",
                "-deadline", "good", "-cpu-used", "4"),
               ("-c:a", "libopus", "-b:a", "128k", "-ac", "2"), _EVEN + ",format=yuv420p"),
        Preset("mp3", "MP3", "Somente o áudio", ".mp3", "mp3",
               (), ("-c:a", "libmp3lame", "-q:a", "2")),
    )
}


def tool(name: str) -> str | None:
    """ffmpeg/ffprobe embutidos no pacote têm prioridade sobre os do sistema."""
    exe = name + (".exe" if sys.platform == "win32" else "")
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle and (Path(bundle) / exe).is_file():
        return str(Path(bundle) / exe)
    return shutil.which(name)


def system_env() -> dict:
    """Ambiente sem o LD_LIBRARY_PATH que o PyInstaller injeta (quebra programas do sistema)."""
    env = dict(os.environ)
    if getattr(sys, "frozen", False) and sys.platform.startswith("linux"):
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        env.pop("LD_LIBRARY_PATH", None)
        if original:
            env["LD_LIBRARY_PATH"] = original
    return env


def _popen_flags() -> dict:
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}


def safe_name(name: str) -> str:
    """Minúsculas, `_` no lugar de espaços, sem acentos, números ou hífens."""
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    words = "".join(c if "a" <= c <= "z" else " " for c in ascii_name.replace("'", "")).split()
    return "_".join(words) or "video"


def _letters(n: int) -> str:
    out = ""
    while n:
        n, r = divmod(n - 1, 26)
        out = chr(ord("b") + r if r < 25 else ord("a")) + out
    return out


def output_path(src: Path, rel_dir: str, dest: Path, ext: str, safe: bool, taken: set) -> Path:
    """Caminho de saída que não é o próprio arquivo de origem nem colide com outro da fila."""
    parts = [safe_name(p) if safe else p for p in Path(rel_dir).parts]
    folder = dest.joinpath(*parts)
    stem = safe_name(src.stem) if safe else src.stem
    for n in itertools.count():
        suffix = "" if n == 0 else (f"_{_letters(n)}" if safe else f" ({n + 1})")
        candidate = folder / f"{stem}{suffix}{ext}"
        same_as_source = candidate.exists() and candidate.samefile(src)
        if os.path.normcase(str(candidate)) not in taken and not same_as_source:
            return candidate


def build_command(ffmpeg: str, preset: Preset, src: Path, out: Path) -> list:
    cmd = [ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-y", "-i", str(src)]
    if preset.video:
        cmd += ["-map", "0:V:0", "-map", "0:a:0?"]
        if preset.filters:
            cmd += ["-vf", preset.filters]
        cmd += preset.video
    else:
        cmd += ["-map", "0:a:0", "-vn"]
    cmd += [*preset.audio, *preset.extra, "-sn", "-dn",
            "-progress", "pipe:1", "-nostats", "-f", preset.muxer, str(out)]
    return cmd


def probe_duration(src: Path) -> float:
    ffprobe = tool("ffprobe")
    if not ffprobe:
        return 0.0
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(src)],
            capture_output=True, text=True, errors="replace", timeout=60,
            env=system_env(), **_popen_flags(),
        )
        return float(result.stdout.strip())
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return 0.0


@dataclass
class Job:
    id: int
    src: str
    rel_dir: str
    size: int
    status: str = "pending"  # pending | running | done | skipped | error | cancelled
    progress: float = 0.0
    out: str = ""
    error: str = ""


class Converter:
    def __init__(self) -> None:
        self.jobs: list[Job] = []
        self.lock = threading.Lock()
        self.running = False
        self._ids = itertools.count(1)
        self._cancel = threading.Event()
        self._procs: set = set()

    # ---- fila ---------------------------------------------------------------
    def add(self, paths) -> int:
        found = []
        for raw in paths:
            path = Path(raw).expanduser()
            if path.is_dir():
                for file in sorted(path.rglob("*")):
                    if file.is_file() and file.suffix.lower() in INPUT_EXTENSIONS:
                        found.append((file, str(file.parent.relative_to(path.parent))))
            elif path.is_file() and path.suffix.lower() in INPUT_EXTENSIONS:
                found.append((path, ""))
        with self.lock:
            known = {job.src for job in self.jobs}
            added = 0
            for file, rel_dir in found:
                src = str(file.resolve())
                if src not in known:
                    known.add(src)
                    self.jobs.append(Job(next(self._ids), src, rel_dir, file.stat().st_size))
                    added += 1
        return added

    def remove(self, job_id: int) -> None:
        with self.lock:
            self.jobs = [j for j in self.jobs if j.id != job_id or j.status == "running"]

    def clear(self) -> None:
        with self.lock:
            self.jobs = [j for j in self.jobs if j.status == "running"]

    def snapshot(self) -> dict:
        with self.lock:
            return {"running": self.running, "jobs": [asdict(j) for j in self.jobs]}

    # ---- execução -----------------------------------------------------------
    def start(self, preset_id: str, dest: str, safe: bool = False,
              skip_existing: bool = True, workers: int = 2) -> None:
        preset = PRESETS.get(preset_id)
        if preset is None:
            raise ValueError("Perfil desconhecido.")
        if not tool("ffmpeg"):
            raise ValueError("ffmpeg não encontrado.")
        if not dest or not Path(dest).expanduser().is_absolute():
            raise ValueError("Escolha a pasta de destino.")
        dest_dir = Path(dest).expanduser()
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ValueError(f"Não foi possível usar a pasta de destino: {exc}") from exc
        with self.lock:
            if self.running:
                raise ValueError("Já existe uma conversão em andamento.")
            batch, taken = [], set()
            for job in self.jobs:
                if job.status == "done":
                    taken.add(os.path.normcase(job.out))
                    continue
                out = output_path(Path(job.src), job.rel_dir, dest_dir, preset.ext, safe, taken)
                taken.add(os.path.normcase(str(out)))
                job.out, job.error, job.progress = str(out), "", 0.0
                job.status = "pending"
                if skip_existing and out.exists():
                    job.status, job.progress = "skipped", 1.0
                else:
                    batch.append(job)
            if not batch:
                return
            self.running = True
            self._cancel.clear()
        workers = max(1, min(int(workers), 8, len(batch)))
        threading.Thread(target=self._run_batch, args=(preset, batch, workers), daemon=True).start()

    def cancel(self) -> None:
        self._cancel.set()
        with self.lock:
            for proc in self._procs:
                proc.terminate()

    def _run_batch(self, preset: Preset, batch: list, workers: int) -> None:
        pending = iter(batch)
        pick = threading.Lock()

        def worker() -> None:
            while True:
                with pick:
                    job = next(pending, None)
                if job is None:
                    return
                if self._cancel.is_set():
                    job.status = "cancelled"
                    continue
                try:
                    self._convert(preset, job)
                except OSError as exc:
                    job.status, job.error = "error", str(exc)

        threads = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.running = False

    def _convert(self, preset: Preset, job: Job) -> None:
        job.status = "running"
        out = Path(job.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        part = out.with_name(out.name + ".part")
        duration = probe_duration(Path(job.src))
        command = build_command(tool("ffmpeg"), preset, Path(job.src), part)
        with tempfile.TemporaryFile() as errors:
            with self.lock:
                if self._cancel.is_set():
                    job.status = "cancelled"
                    return
                proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors,
                                        env=system_env(), **_popen_flags())
                self._procs.add(proc)
            try:
                for line in proc.stdout:
                    key, _, value = line.decode(errors="replace").strip().partition("=")
                    if key == "out_time_us" and duration and value.isdigit():
                        job.progress = min(int(value) / 1e6 / duration, 0.99)
                code = proc.wait()
            finally:
                proc.stdout.close()
                with self.lock:
                    self._procs.discard(proc)
            errors.seek(0)
            message = errors.read().decode(errors="replace").strip()
        if self._cancel.is_set():
            part.unlink(missing_ok=True)
            job.status, job.progress = "cancelled", 0.0
        elif code != 0:
            part.unlink(missing_ok=True)
            job.status, job.error = "error", message[-400:] or f"ffmpeg saiu com código {code}"
        else:
            os.replace(part, out)
            job.status, job.progress = "done", 1.0
