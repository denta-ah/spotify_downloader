# Music Downloader GUI (spotDL)

![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![GUI](https://img.shields.io/badge/GUI-Tkinter-informational)
![Engine](https://img.shields.io/badge/Engine-spotDL-1DB954)
![License](https://img.shields.io/badge/License-MIT-green)

Aplikasi desktop sederhana untuk mengunduh lagu, album, dan playlist Spotify sebagai file audio lengkap dengan metadata dan sampul album. Dibuat dengan Python (Tkinter) dan [spotDL](https://github.com/spotDL/spotify-downloader).

## Daftar Isi

- [Tampilan](#tampilan)
- [Fitur](#fitur)
- [Persyaratan](#persyaratan)
- [Instalasi](#instalasi)
- [Cara Pakai](#cara-pakai)
- [Pengaturan](#pengaturan)
- [Batasan](#batasan)
- [Pemecahan Masalah](#pemecahan-masalah)
- [Struktur Proyek](#struktur-proyek)
- [Penafian](#penafian)
- [Lisensi](#lisensi)

## Tampilan

![Tampilan Music Downloader](docs/screenshot.png)

*Tangkapan layar di Linux dengan data contoh. Gaya jendela mengikuti sistem operasi.*

## Fitur

- **Banyak jenis input:** link lagu, album, playlist, atau artis Spotify, atau ketik langsung `Artis - Judul`. Satu baris satu permintaan.
- **Format audio:** mp3, m4a, flac, ogg, opus, dan wav.
- **Pilihan kualitas (bitrate)** dan **sumber audio**: YouTube Music, YouTube, SoundCloud, atau Bandcamp.
- **Metadata dan sampul album** disematkan otomatis oleh spotDL.
- **Jika file sudah ada:** lewati, timpa, atau perbarui metadata saja.
- **Susun ke folder Artis/Album** (opsional).
- **Progress keseluruhan, log, dan tombol Stop.**
- **Akun pengembang Spotify** (Client ID/Secret) opsional, jika spotDL sering gagal atau terkena batas permintaan.

## Persyaratan

| Komponen | Keterangan |
|---|---|
| [Python](https://www.python.org/) 3.11 atau lebih baru | Beserta Tkinter |
| [spotDL](https://github.com/spotDL/spotify-downloader) | Dipasang lewat `pip` |
| [FFmpeg](https://ffmpeg.org/) | Wajib, untuk konversi audio |
| [Deno](https://deno.com/) | Sangat disarankan, agar pencarian di YouTube berjalan lancar |

## Instalasi

Unduh kode program :

```bash
git clone https://github.com/denta-ah/spotify_downloader.git
cd spotify_downloader
```

Bisa juga lewat **Code > Download ZIP**.

### Windows

```powershell
winget install Python.Python.3.13
winget install Gyan.FFmpeg
winget install DenoLand.Deno
```

Tutup lalu buka kembali PowerShell, masuk ke folder proyek, lalu:

```powershell
py -m pip install -U -r requirements.txt
py spotdl_gui.py
```

### Linux (Ubuntu/Debian)

```bash
sudo apt install python3 python3-tk python3-venv ffmpeg
python3 -m venv .venv
source .venv/bin/activate
pip install -U -r requirements.txt
python3 spotdl_gui.py
```

Pasang Deno mengikuti [panduan resminya](https://docs.deno.com/runtime/getting_started/installation/).

### macOS

Memerlukan [Homebrew](https://brew.sh/).

```bash
brew install python python-tk ffmpeg deno
python3 -m venv .venv
source .venv/bin/activate
pip install -U -r requirements.txt
python3 spotdl_gui.py
```

> Di Linux dan macOS, jalankan `source .venv/bin/activate` setiap membuka terminal baru.

Jika FFmpeg atau Deno belum terpasang, spotDL dapat mengunduhnya sendiri: `spotdl --download-ffmpeg` dan `spotdl --download-deno`.

## Cara Pakai

1. Tempel link Spotify atau ketik judul lagu. Satu permintaan per baris, misalnya:

   ```text
   https://open.spotify.com/playlist/xxxxxxxxxxxxxxxx
   Coldplay - Yellow
   ```

2. Pilih **Format**, **Kualitas**, dan **Sumber audio**.
3. Tentukan folder pada **Simpan ke** (bawaannya folder `Music`).
4. Klik **Download**. Klik **Stop** untuk menghentikan.

## Pengaturan

| Pengaturan | Pilihan | Keterangan |
|---|---|---|
| Format | mp3, m4a, flac, ogg, opus, wav | Format file hasil |
| Kualitas | auto, 128k, 192k, 256k, 320k, disable | `auto` mengikuti kualitas sumber; `disable` tanpa pengaturan bitrate |
| Sumber audio | YouTube Music, YouTube, SoundCloud, Bandcamp | Tempat audio dicari dan diambil |
| Jika file ada | Lewati / Timpa / Perbarui metadata | Perilaku jika lagu sudah ada di folder |
| Susun ke folder Artis/Album | Centang / tidak | Hasil disimpan sebagai `Artis/Album/Judul.ext`; jika tidak, `Artis - Judul.ext` |

Karena bawaannya melewati file yang sudah ada, playlist yang terhenti bisa dilanjutkan dengan menjalankannya lagi.

## Batasan

- Audio diambil dari sumber pencocokan, **bukan dari Spotify**, jadi kualitas mengikuti sumber tersebut. Beberapa lagu bisa salah cocok atau tidak ditemukan; lihat log.
- Playlist harus **publik**. Playlist privat dan "Liked Songs" memerlukan login Spotify (`--user-auth`) yang belum tersedia di GUI ini.
- Playlist buatan Spotify (editorial/algoritmik) bisa gagal dibaca karena pembatasan API Spotify.
- Playlist besar bisa terkena batas permintaan Spotify.

## Pemecahan Masalah

| Masalah | Solusi |
|---|---|
| `spotDL belum terpasang` | `pip install -U -r requirements.txt` dengan Python yang sama dengan yang menjalankan aplikasi (Windows: `py -m pip ...`) |
| `FFmpeg belum ditemukan` | Pasang FFmpeg, letakkan di folder proyek, atau jalankan `spotdl --download-ffmpeg` |
| Lagu tidak ditemukan atau gagal diunduh | Perbarui spotDL; pastikan Deno terpasang; coba sumber audio lain |
| Gagal atau kena batas permintaan Spotify | Isi Client ID/Secret dari [Spotify Developer Dashboard](https://developer.spotify.com/dashboard) di kolom opsional |
| File sementara tersisa setelah Stop | Boleh dihapus |

## Struktur Proyek

```text
spotdl-gui/
├── docs/
│   └── screenshot.png
├── LICENSE
├── README.md
├── requirements.txt
└── spotdl_gui.py
```

## Penafian

Gunakan aplikasi ini hanya untuk musik milik sendiri, berlisensi bebas, atau yang diizinkan pemiliknya. Pengguna bertanggung jawab mematuhi hukum hak cipta serta ketentuan layanan Spotify dan sumber audio. Proyek ini tidak berafiliasi dengan Spotify, YouTube, maupun tim spotDL.

## Lisensi

Dirilis di bawah [Lisensi MIT](LICENSE). spotDL, FFmpeg, dan Deno tidak disertakan dan memiliki lisensi masing-masing.

## Ucapan Terima Kasih

- [spotDL](https://github.com/spotDL/spotify-downloader) sebagai mesin pengunduh
- [FFmpeg](https://ffmpeg.org/) untuk konversi audio
- [Deno](https://deno.com/) sebagai runtime JavaScript
