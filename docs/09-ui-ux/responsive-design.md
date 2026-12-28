# Responsive Design

**Status:** DRAFT
**Last Updated:** 2026-12-28

## Purpose

Menjelaskan breakpoint yang dipakai di CSS SUNOVATE, perilaku tata letak di setiap breakpoint, dan persyaratan ukuran target sentuh.

## Status

- **CONFIRMED:** Breakpoint utama `max-width: 767px` (ponsel dan layar luar ponsel lipat), 768px sampai 1000px (tablet dan layar dalam ponsel lipat), 900px, dan 560px didefinisikan di `apps/web/src/app/globals.css` dan `wireframe.css`.
- **PROPOSED:** Perangkat utama adalah desktop atau laptop kantor; tampilan tablet dan ponsel harus tetap dapat dipakai untuk membaca dan pencarian.
- **OPEN QUESTION:** Apakah penggunaan dari perangkat seluler diizinkan dan pada jaringan apa (terkait OQ-07).

## Breakpoint

| Rentang | Perilaku (sumber: `globals.css`) |
|---|---|
| Di atas 1000px | Shell dua kolom: menu samping 248px dan area kerja fleksibel. Metrik dalam 4 kolom. |
| 768px sampai 1000px | Menu samping tetap terlihat, lebih sempit (208px). Di 900px ke bawah kolom cari pindah ke baris kedua dan metrik menjadi 2 kolom. |
| 767px ke bawah | Shell satu kolom. Menu dilipat di balik tombol "Menu" pada bilah navy setinggi 64px dan membuka ke bawah (DEC-20261228-02). Kolom cari, panduan, lonceng, dan akun berada dalam satu baris; nama akun tampil di menu akun. Tab Monitoring Kerja turun ke baris berikutnya. |
| 560px ke bawah | Padding horizontal `main` menjadi 1rem. Kepala halaman menumpuk vertikal. Metrik dan `.detail-grid` menjadi 1 kolom. Formulir pencarian menumpuk vertikal. |

```mermaid
flowchart LR
    A["Di atas 1000px"] --> B["Menu samping 248px, metrik 4 kolom"]
    C["768px sampai 1000px"] --> D["Menu samping 208px"]
    E["767px ke bawah"] --> F["Tombol Menu, satu kolom"]
```

## Tabel

- **CONFIRMED:** Tabel dibungkus `.table-wrap` dengan `overflow-x: auto`, dan elemen `table` memiliki `min-width: 640px` sehingga tabel digulir horizontal pada layar sempit, bukan dipadatkan (sumber: `globals.css`).
- **PROPOSED:** Kolom pertama berisi identitas record (judul atau nama item) agar tetap bermakna saat digulir.
- **PROPOSED:** Area gulir tabel dapat difokuskan dengan keyboard dan memiliki label (lihat [Accessibility](accessibility.md)).
- **PROPOSED:** Tabel tidak diubah menjadi kartu pada layar sempit; konsisten dengan aturan "tabel didahulukan" di [Design System](design-system.md).

## Target sentuh

- **PROPOSED:** Ukuran target minimum 24 x 24 CSS pixel sesuai WCAG 2.2 kriteria 2.5.8 (Target Size Minimum, level AA), atau jarak antartarget yang memadai sesuai kriteria tersebut.
- **PROPOSED:** Kontrol utama (item navigasi, tombol formulir, tombol kirim Hermes) ditargetkan sekitar 44 x 44 CSS pixel pada layar sentuh sebagai praktik yang lebih nyaman.
- **PROPOSED:** Ukuran aktual item navigasi dan tombol diverifikasi pada perangkat nyata atau emulasi perangkat; padding pada `globals.css` belum diukur terhadap ambang ini.

## Persyaratan lain

- **PROPOSED:** Tidak ada scroll horizontal pada level halaman di lebar 320px CSS, kecuali di dalam area tabel.
- **PROPOSED:** Label SIMULATED_DATA tetap terlihat di semua breakpoint.
- **PROPOSED:** Teks tidak terpotong saat zoom 200%.
- **PROPOSED:** Tidak menambah breakpoint baru tanpa kebutuhan konkret.

## Acceptance Criteria

- **PROPOSED:** Test end-to-end Playwright memeriksa route utama pada lebar 1280px, 768px, dan 375px tanpa overflow halaman.
- **CONFIRMED:** Di 767px ke bawah, menu dibuka dan ditutup lewat tombol dengan `aria-expanded`, tombol Escape, atau dengan memilih halaman; tidak ada gulir ke samping pada menu (diuji `pnpm e2e`).

## Related Documents

- [Design System](design-system.md)
- [Accessibility](accessibility.md)
- [Navigation](navigation.md)
- [Frontend Testing](../10-testing/frontend-testing.md)
