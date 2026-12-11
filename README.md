# Altis Converter

Conversor de vídeo com interface gráfica para Windows e Linux, com um perfil pronto para a
central multimídia original do Corolla 2016.

## Recursos

- Entrada: MP4, M4V, MKV, AVI, DivX, MOV, WMV, FLV, WebM, MPG, VOB, TS, 3GP, RMVB e outros
- Saída: MP4 (original, 720p, 1080p), MKV, MOV, AVI, WebM, MP3 e o perfil **Corolla 2016**
- Arquivos ou pastas inteiras (a estrutura de pastas é mantida), também por arrastar e soltar
- Várias conversões ao mesmo tempo, progresso, cancelamento e retomada (pula o que já existe)
- Opção de nomes simples: minúsculas, com `_`, sem acentos, números ou hífen
- Nunca altera o arquivo original
- Tema escuro e claro; ffmpeg embutido; funciona sem internet

## Instalação

Baixe da página de [Releases](../../releases):

- **Windows:** execute o `AltisConverter-Setup-*.exe`. O instalador não é assinado, então o
  SmartScreen pode pedir confirmação ("Mais informações" → "Executar assim mesmo").
- **Linux (Debian/Ubuntu):** `sudo apt install ./altis-converter_*_amd64.deb`

## Perfil Corolla 2016

Testado na central original de um Corolla 2016: só tocou, por pendrive, MP4 com vídeo
MPEG-4 Simple Profile 320×240, 25 fps, e áudio AAC. Resoluções 480×360 e 640×480, H.264,
DivX, WMV e MPEG-2 não tocaram. Use pendrive FAT32 e, com o carro parado, freio de mão puxado.
Outras versões da central podem se comportar de forma diferente.

## Rodar a partir do código

Precisa de Python 3.10+ e ffmpeg/ffprobe no PATH.

```bash
python3 -m venv .venv --system-site-packages   # no Linux, aproveita o python3-gi do sistema
. .venv/bin/activate                           # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python altis/launcher.py
```

Testes: `python -m unittest discover -s tests -v`

## Empacotar

Coloque `ffmpeg` e `ffprobe` (estáticos) em `build/bin/` e rode
`pyinstaller packaging/altis-converter.spec --noconfirm`. Depois, `packaging/build-deb.sh <versão>`
no Linux, ou `iscc packaging\installer.iss` no Windows. O workflow
[`build.yml`](.github/workflows/build.yml) faz os dois e publica uma Release a cada push na `main`.

O ffmpeg distribuído nos pacotes é licenciado sob a GPL
([BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds)).
