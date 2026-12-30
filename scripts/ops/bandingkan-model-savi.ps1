# Bandingkan model AI untuk SAVI AI di komputer server uji (Jalur A: Ollama lokal).
# Untuk setiap model: model "savi-uji" dibuat ulang dari model itu, lalu delapan pertanyaan
# (pnpm demo:savi --tambahan) diajukan lewat SUNOVATE yang sedang menyala. Hasilnya dirangkum ke satu berkas
# di Desktop: ketepatan, waktu jawaban pertama (model baru dimuat) dan berikutnya, kecepatan
# menulis, memori yang dipakai, lisensi, dan isi jawaban untuk dibandingkan oleh manusia.
# Setelah selesai (juga bila gagal di tengah), "savi-uji" dikembalikan ke model asal.
#
# Syarat: SUNOVATE menyala dengan SAVI memakai model lokal (HERMES_AGENT_MODEL=savi-uji), Ollama berjalan.
# Mengunduh model baru memerlukan persetujuan mentor dan TIK. Skrip menanyakan dulu sebelum mengunduh.
# Jalankan di PowerShell (tidak perlu administrator):
#   powershell -ExecutionPolicy Bypass -File .\scripts\ops\bandingkan-model-savi.ps1
# Pilihan: -Model qwen2.5:1.5b,qwen2.5:7b   -Ulang 3 (putaran delapan pertanyaan per model; bawaan 2)
#          -DenganBeban (tambah uji 25 pengguna per model, +4 menit per model)
#          -ModelAsal qwen2.5:3b   -InstallDir D:\SUNOVATE   -Ya (tidak bertanya sebelum mengunduh)
# Pertanyaan 3-5 ditolak SUNOVATE sebelum sampai ke model, jadi perbedaan antar-model terlihat dari
# pertanyaan 1-2 dan 6-8: ketepatan, waktu, dan isi jawabannya.
# Qwen3.5 berpikir dulu sebelum menjawab dan itu sangat lama tanpa kartu grafis. Skrip memastikan
# .env berisi HERMES_AGENT_REASONING_EFFORT=none, lalu menyalakan ulang SUNOVATE bila baru ditambahkan.
# Rujukan: docs/11-operations/office-server-trial.md (bagian "Banding model SAVI AI")

param(
    [string[]]$Model = @("qwen2.5:3b", "qwen3.5:2b-q4_K_M", "qwen3.5:4b-q4_K_M"),
    [string]$ModelAsal = "qwen2.5:3b",
    [string]$InstallDir = "C:\SUNOVATE",
    [ValidateRange(1, 5)][int]$Ulang = 2,
    [switch]$DenganBeban,
    [switch]$Ya
)

# Dengan "powershell -File", -Model a,b sampai sebagai satu teks; pecah di koma.
$Model = @($Model | ForEach-Object { $_ -split "," } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$ollama = "http://127.0.0.1:11434"

# Lisensi menurut pengumuman resmi Qwen2.5 (qwenlm.github.io/blog/qwen2.5-llm): 3B memakai
# Qwen Research License (bukan untuk penggunaan komersial), 72B memakai Qwen License, sisanya Apache 2.0.
# Qwen3.5: Apache 2.0 menurut halaman model resminya (huggingface.co/Qwen/Qwen3.5-2B, ollama.com/library/qwen3.5).
$lisensi = @{
    "qwen2.5:0.5b" = "Apache 2.0"; "qwen2.5:1.5b" = "Apache 2.0"; "qwen2.5:3b" = "Qwen Research (non-komersial)";
    "qwen2.5:7b" = "Apache 2.0"; "qwen2.5:14b" = "Apache 2.0"; "qwen2.5:32b" = "Apache 2.0"; "qwen2.5:72b" = "Qwen License";
    "qwen3.5:2b-q4_K_M" = "Apache 2.0"; "qwen3.5:4b-q4_K_M" = "Apache 2.0"
}
# Perkiraan ukuran unduhan (GB) versi bawaan Ollama, untuk peringatan ruang disk dan memori.
$ukuran = @{ "qwen2.5:0.5b" = 0.4; "qwen2.5:1.5b" = 1.0; "qwen2.5:3b" = 1.9; "qwen2.5:7b" = 4.7; "qwen2.5:14b" = 9.0;
    "qwen3.5:2b-q4_K_M" = 1.9; "qwen3.5:4b-q4_K_M" = 3.3 }

function Tulis([string]$teks, [string]$warna = "Gray") { Write-Host $teks -ForegroundColor $warna }
function Gagal([string]$teks) { Write-Host $teks -ForegroundColor Red; exit 2 }

function Buat-SaviUji([string]$dari) {
    $mf = Join-Path $env:TEMP "sunovate-banding-Modelfile"
    [IO.File]::WriteAllLines($mf, @(("FROM " + $dari), "PARAMETER num_ctx 8192"), (New-Object Text.UTF8Encoding $false))
    ollama create savi-uji -f $mf | Out-Null
    if ($LASTEXITCODE -ne 0) { throw ("ollama create dari " + $dari + " keluar dengan kode " + $LASTEXITCODE) }
}
function Lepas-Model {
    # keep_alive 0 mengeluarkan model dari memori, jadi pertanyaan pertama berikutnya mengukur waktu muat.
    $body = @{ model = "savi-uji"; keep_alive = 0 } | ConvertTo-Json
    try { Invoke-RestMethod -Uri ($ollama + "/api/generate") -Method Post -Body $body -ContentType "application/json" -TimeoutSec 60 | Out-Null } catch { }
    Start-Sleep -Seconds 3
}
function Terbaru([string]$folder, [string]$pola) {
    Get-ChildItem -Path $folder -Filter $pola -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
}
function Baca-Json([string]$berkas) {
    # Berkas ditulis Python sebagai UTF-8; PowerShell 5.1 perlu diberi tahu agar huruf tidak rusak.
    return ([IO.File]::ReadAllText($berkas, [Text.Encoding]::UTF8) | ConvertFrom-Json)
}

# --- Pemeriksaan awal --------------------------------------------------------------------------
Tulis "SUNOVATE - banding model SAVI AI" "Cyan"
if (-not (Test-Path (Join-Path $InstallDir "package.json"))) { Gagal ("Folder SUNOVATE tidak ditemukan di " + $InstallDir + ". Pakai -InstallDir.") }
$envFile = Join-Path $InstallDir ".env"
$envIsi = if (Test-Path $envFile) { [IO.File]::ReadAllText($envFile) } else { "" }
if ($envIsi -notmatch "(?m)^HERMES_MODE=hermes_agent\s*$" -or $envIsi -notmatch "(?m)^HERMES_AGENT_MODEL=savi-uji\s*$") {
    Gagal "SAVI belum memakai model lokal (.env harus berisi HERMES_MODE=hermes_agent dan HERMES_AGENT_MODEL=savi-uji). Jalankan pasang-server-uji-savi.ps1 dulu."
}
try { $sehat = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/v1/health" -TimeoutSec 10 } catch { $sehat = $null }
if (-not $sehat -or $sehat.data.status -ne "ok") { Gagal "SUNOVATE belum menyala. Jalankan nyalakan-sunovate.ps1 dulu, lalu ulangi." }
try { $tags = Invoke-RestMethod -Uri ($ollama + "/api/tags") -TimeoutSec 10 } catch { Gagal "Ollama tidak berjalan di 127.0.0.1:11434." }
$adaLokal = @($tags.models | ForEach-Object { $_.name })

# Tanpa ini Qwen3.5 berpikir beberapa menit sebelum menjawab. Model lain mengabaikannya.
if ($envIsi -notmatch "(?m)^HERMES_AGENT_REASONING_EFFORT=none\s*$") {
    Tulis "Menambahkan HERMES_AGENT_REASONING_EFFORT=none ke .env, lalu menyalakan ulang SUNOVATE..." "Yellow"
    $baris = @([IO.File]::ReadAllLines($envFile) | Where-Object { $_ -notmatch "^HERMES_AGENT_REASONING_EFFORT=" }) + "HERMES_AGENT_REASONING_EFFORT=none"
    [IO.File]::WriteAllLines($envFile, [string[]]$baris, (New-Object Text.UTF8Encoding $false))
    & powershell -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "nyalakan-sunovate.ps1") -InstallDir $InstallDir | Out-Host
    if ($LASTEXITCODE -ne 0) { Gagal "SUNOVATE tidak menyala kembali. Jalankan nyalakan-sunovate.ps1, lalu ulangi skrip ini." }
}

$ramGB = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB, 1)
$drive = if ($env:OLLAMA_MODELS) { (Get-Item $env:OLLAMA_MODELS).PSDrive.Name } else { $HOME.Substring(0, 1) }
$bebasGB = [math]::Round((Get-PSDrive $drive).Free / 1GB, 1)
Tulis ("RAM komputer " + $ramGB + " GB, ruang kosong drive " + $drive + ": " + $bebasGB + " GB")

if ($adaLokal -notcontains $ModelAsal -and $adaLokal -notcontains ($ModelAsal + ":latest")) {
    Gagal ("Model asal " + $ModelAsal + " tidak ada di komputer ini. Pakai -ModelAsal dengan model yang dipakai savi-uji sekarang.")
}

$daftar = @()
foreach ($m in $Model) {
    $perlu = if ($ukuran.ContainsKey($m)) { $ukuran[$m] } else { 0 }
    # Perkiraan: 1,3 kali ukuran berkas model ditambah 3,2 GB untuk SUNOVATE dan Windows. Di PR342-1
    # (7,9 GB), model 1,9 GB memakai paling banyak 63% RAM saat uji beban; perkiraan ini di atasnya.
    if ($perlu -gt 0 -and ($perlu * 1.3 + 3.2) -gt $ramGB) {
        Tulis ("LEWATI " + $m + ": RAM " + $ramGB + " GB tidak cukup (perlu sekitar " + [math]::Round($perlu * 1.3 + 3.2, 1) + " GB).") "Yellow"
        continue
    }
    $daftar += $m
}
if (-not $daftar) { Gagal "Tidak ada model yang bisa diuji di komputer ini." }

$unduh = @($daftar | Where-Object { $adaLokal -notcontains $_ })
if ($unduh) {
    $total = ($unduh | ForEach-Object { if ($ukuran.ContainsKey($_)) { $ukuran[$_] } else { 0 } } | Measure-Object -Sum).Sum
    Tulis ""
    Tulis ("Model yang perlu diunduh: " + ($unduh -join ", ") + " (sekitar " + $total + " GB).") "Yellow"
    Tulis "Mengunduh model baru ke komputer kantor perlu persetujuan mentor dan TIK." "Yellow"
    if ($total + 2 -gt $bebasGB) { Gagal "Ruang disk tidak cukup untuk unduhan ini." }
    if (-not $Ya) {
        $jawab = Read-Host "Sudah disetujui dan lanjut mengunduh? Ketik YA"
        if ($jawab -ne "YA") { Tulis "Dibatalkan. Tidak ada yang diunduh atau diubah."; exit 0 }
    }
}

$stamp = Get-Date -Format "yyyyMMdd-HHmm"
$desktop = [Environment]::GetFolderPath("Desktop")
$akar = Join-Path $desktop ("SUNOVATE-banding-model-" + $stamp)
New-Item -ItemType Directory -Force -Path $akar | Out-Null
$hasil = @()

# --- Uji per model -----------------------------------------------------------------------------
try {
    foreach ($m in $daftar) {
        Tulis ""
        Tulis ("=== " + $m + " ===") "Cyan"
        $catat = [ordered]@{ model = $m; lisensi = $(if ($lisensi.ContainsKey($m)) { $lisensi[$m] } else { "cek sendiri" }); status = "OK" }
        try {
            if ($adaLokal -notcontains $m) {
                Tulis "Mengunduh..."
                ollama pull $m | Out-Host
                if ($LASTEXITCODE -ne 0) { throw ("ollama pull keluar dengan kode " + $LASTEXITCODE) }
            }
            Buat-SaviUji $m
            Lepas-Model
            $folder = Join-Path $akar ($m -replace "[:/\\]", "-")
            New-Item -ItemType Directory -Force -Path $folder | Out-Null

            Push-Location $InstallDir
            try {
                for ($u = 1; $u -le $Ulang; $u++) {
                    Tulis ("Delapan pertanyaan SAVI, putaran " + $u + " dari " + $Ulang + "...")
                    pnpm demo:savi --tambahan --keluaran $folder | Out-Host
                    Start-Sleep -Seconds 2
                }
                $memori = $null
                try {
                    $ps = Invoke-RestMethod -Uri ($ollama + "/api/ps") -TimeoutSec 10
                    $jalan = @($ps.models | Where-Object { $_.name -like "savi-uji*" }) | Select-Object -First 1
                    if ($jalan) { $memori = [math]::Round($jalan.size / 1GB, 1) }
                } catch { }
                $catat.memori_gb = $memori

                $body = @{ model = "savi-uji"; prompt = "Jelaskan singkat dalam dua kalimat apa itu Surat Utang Negara."; stream = $false; think = $false } | ConvertTo-Json
                $r = Invoke-RestMethod -Uri ($ollama + "/api/generate") -Method Post -Body $body -ContentType "application/json" -TimeoutSec 600
                $catat.token_per_detik = if ($r.eval_duration -gt 0) { [math]::Round($r.eval_count / ($r.eval_duration / 1e9), 1) } else { $null }

                if ($DenganBeban) {
                    Tulis "Uji 25 pengguna (sekitar 3 menit)..."
                    pnpm demo:workload --keluaran $folder | Out-Host
                    # Uji beban memakai banyak upaya masuk; tunggu agar batas masuk tidak mengganggu model berikutnya.
                    Start-Sleep -Seconds 60
                }
            } finally { Pop-Location }

            $putaran = @(Get-ChildItem -Path $folder -Filter "SUNOVATE-uji-savi-*.json" | Sort-Object Name | ForEach-Object { Baca-Json $_.FullName })
            if (-not $putaran) { throw "laporan pertanyaan tidak terbentuk" }
            $semua = @($putaran | ForEach-Object { $_.hasil })
            $catat.sesuai = @($semua | Where-Object { $_.sesuai }).Count
            $catat.jumlah = $semua.Count
            # Jawaban pertama putaran pertama termasuk waktu memuat model; sisanya jawaban model yang sudah siap.
            $catat.detik_pertama = [double]$putaran[0].hasil[0].detik
            $siap = @(for ($k = 1; $k -lt $semua.Count; $k++) { if ($semua[$k].keputusan -eq "ANSWERED") { [double]$semua[$k].detik } })
            $catat.detik_lanjut = if ($siap) { [math]::Round(($siap | Measure-Object -Average).Average, 1) } else { $null }
            $catat.savi = $putaran[0]
            $catat.putaran = $putaran
            if ($DenganBeban) {
                $jb = Terbaru $folder "SUNOVATE-uji-beban-*.json"
                if ($jb) {
                    $beban = Baca-Json $jb.FullName
                    $catat.beban_layak = [bool]$beban.layak
                    $catat.beban_p95_ms = $beban.p95_halaman_biasa_ms
                    $sv = $beban.per_aksi.'SAVI AI'
                    if ($sv) { $catat.beban_savi_median_s = [math]::Round($sv.median_ms / 1000, 1); $catat.beban_savi_gagal = $sv.gagal }
                }
            }
            Tulis ("Selesai: " + $catat.sesuai + "/" + $catat.jumlah + " sesuai, jawaban pertama " + $catat.detik_pertama + " detik, berikutnya rata-rata " + $catat.detik_lanjut + " detik") "Green"
        } catch {
            $catat.status = "GAGAL - " + $_.Exception.Message
            Tulis ($m + " gagal: " + $_.Exception.Message) "Red"
        }
        $hasil += [pscustomobject]$catat
    }
} finally {
    Tulis ""
    Tulis ("Mengembalikan savi-uji ke " + $ModelAsal + "...") "Cyan"
    try { Buat-SaviUji $ModelAsal; Lepas-Model; Tulis "savi-uji kembali seperti semula." "Green" }
    catch { Tulis ("PERHATIAN: gagal mengembalikan savi-uji. Jalankan: ollama create savi-uji dengan FROM " + $ModelAsal) "Red" }
}

# --- Rangkuman -------------------------------------------------------------------------------
$b = New-Object System.Collections.Generic.List[string]
$b.Add("BANDING MODEL SAVI AI - SUNOVATE")
$b.Add("Waktu: " + (Get-Date -Format "dd-MM-yyyy HH.mm") + "   Komputer: " + $env:COMPUTERNAME + "   RAM: " + $ramGB + " GB")
$b.Add("Cara uji: delapan pertanyaan (pnpm demo:savi --tambahan), " + $Ulang + " putaran per model. Pertanyaan 1-2 dan 6-8 harus dijawab")
$b.Add("dengan rujukan; pertanyaan 3-5 harus ditolak dan ditolak SUNOVATE sebelum sampai ke model, jadi")
$b.Add("perbedaan antar-model terlihat dari pertanyaan 1-2 dan 6-8. 'Pertama' = jawaban pertama setelah model")
$b.Add("dikeluarkan dari memori (termasuk waktu memuat). 'Siap' = rata-rata jawaban berikutnya yang dijawab.")
$b.Add("Data contoh; savi-uji sudah dikembalikan ke " + $ModelAsal + ".")
$b.Add("")
$kepala = "{0,-20} {1,-30} {2,8} {3,10} {4,10} {5,9} {6,8}" -f "Model", "Lisensi", "Sesuai", "Pertama", "Siap", "Token/dt", "Memori"
$b.Add($kepala)
$b.Add(("-" * $kepala.Length))
foreach ($h in $hasil) {
    if ($h.status -ne "OK") { $b.Add(("{0,-20} {1,-30} {2}" -f $h.model, $h.lisensi, $h.status)); continue }
    $b.Add(("{0,-20} {1,-30} {2,8} {3,9}s {4,9}s {5,9} {6,6}GB" -f $h.model, $h.lisensi, ("" + $h.sesuai + "/" + $h.jumlah), $h.detik_pertama, $h.detik_lanjut, $h.token_per_detik, $h.memori_gb))
}
if ($DenganBeban) {
    $b.Add("")
    $b.Add("Uji 25 pengguna per model:")
    foreach ($h in $hasil | Where-Object { $_.status -eq "OK" }) {
        $b.Add(("  {0,-20} layak: {1,-5}  P95 halaman biasa: {2} ms  SAVI median: {3} s  SAVI gagal: {4}" -f $h.model, $h.beban_layak, $h.beban_p95_ms, $h.beban_savi_median_s, $h.beban_savi_gagal))
    }
}
$b.Add("")
$b.Add("Catatan lisensi: Qwen2.5-3B memakai Qwen Research License (bukan untuk penggunaan komersial);")
$b.Add("Qwen2.5-1.5B, Qwen2.5-7B, dan Qwen3.5 memakai Apache 2.0. Sumber: qwenlm.github.io/blog/qwen2.5-llm,")
$b.Add("ollama.com/library/qwen3.5")
$b.Add("")
$b.Add("ISI JAWABAN PER PERTANYAAN (untuk dinilai manusia)")
$ok = @($hasil | Where-Object { $_.status -eq "OK" })
if ($ok) {
    for ($i = 0; $i -lt @($ok[0].savi.hasil).Count; $i++) {
        $b.Add("")
        $b.Add(("=" * 78))
        $b.Add(("" + ($i + 1) + ". " + $ok[0].savi.hasil[$i].pertanyaan + "   (harapan: " + $ok[0].savi.hasil[$i].harapan + ")"))
        foreach ($h in $ok) {
            $x = $h.savi.hasil[$i]
            $b.Add("")
            $putusan = if ($x.keputusan -eq "ANSWERED") { "dijawab" } elseif ("" + $x.keputusan -like "GAGAL*") { "" + $x.keputusan } else { "ditolak" }
            $waktu = @($h.putaran | ForEach-Object { "" + $_.hasil[$i].detik }) -join " / "
            $cek = @($h.putaran | Where-Object { -not $_.hasil[$i].sesuai }).Count
            $b.Add(("--- " + $h.model + ": " + $putusan + ", " + $waktu + " detik, " + @($x.rujukan).Count + " rujukan" + $(if ($cek) { "  [PERLU DICEK di " + $cek + " putaran]" } else { "" })))
            if ($x.keputusan -ne "ANSWERED") { continue }
            $teks = ("" + $x.jawaban).Trim()
            if (-not $teks) { $teks = "-" }
            foreach ($baris in ($teks -split "`r?`n")) { $b.Add("    " + $baris) }
        }
    }
}
$b.Add("")
$b.Add("Laporan lengkap per model ada di folder: " + $akar)
$b.Add("Model yang diunduh untuk uji ini tetap tersimpan. Untuk menghapus: ollama rm <nama model>")
$ringkas = Join-Path $akar "RINGKASAN-banding-model.txt"
[IO.File]::WriteAllLines($ringkas, $b, (New-Object Text.UTF8Encoding $true))

Tulis ""
Tulis $kepala "Cyan"
foreach ($h in $hasil) {
    if ($h.status -ne "OK") { Tulis (("{0,-20} {1}" -f $h.model, $h.status)) "Red"; continue }
    Tulis (("{0,-20} {1,-30} {2,8} {3,9}s {4,9}s {5,9} {6,6}GB" -f $h.model, $h.lisensi, ("" + $h.sesuai + "/" + $h.jumlah), $h.detik_pertama, $h.detik_lanjut, $h.token_per_detik, $h.memori_gb))
}
Tulis ""
Tulis ("Rangkuman disimpan di: " + $ringkas) "Green"
