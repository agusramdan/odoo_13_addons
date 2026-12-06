# devps-cli

CLI untuk konfigurasi lingkungan development Odoo 13 pada Ubuntu 22.04/24.04. Implementasi masih berlangsung: pendaftaran target, pemeriksaan setup dan preview tersedia; pengelolaan layanan lengkap, operasi Odoo dan restore belum siap digunakan. Memerlukan Python 3.10+ dan library standar Python. Jalankan `./.devps/devps-cli --help` untuk daftar perintah.

Status 0 menunjukkan operasi konfigurasi atau perintah lifecycle selesai. Status 2 menunjukkan argumen salah, operasi diblokir, hasil parsial, atau hasil provisional; periksa output karena pada status PARTIAL atau PROVISIONAL perubahan mungkin sudah terjadi. Kesiapan layanan tidak disimpulkan dari exit code.

## Konfigurasi dan akses

Ubah `.devps/config.json` atau gunakan `--config /path/config.json`. Formatnya JSON dengan contoh di `config.example.json`:

```json
{"version": 1, "workspaces": {"alpha": {"path": "/srv/alpha", "database": "alpha_db"}}}
```

Setiap path harus absolut, dinormalisasi dan tidak bersarang dalam workspace lain; nama database harus unik. File ini hanya berisi konfigurasi nonrahasia. Jalankan `config check`, `workspace list` dan `workspace select --workspace alpha`. `workspace status --workspace alpha` menunjukkan target konfigurasi; belum membuktikan kesiapan layanan.

CLI dapat dijalankan dari SSH langsung atau terminal VS Code Remote SSH/devcontainer jika Python, konfigurasi, path kode dan socket Docker tersedia dalam konteks tersebut. Path dan akses Docker dapat berbeda antar konteks; status pemilihan konfigurasi tidak membuktikan kedua jalur mengarah ke daemon atau layanan yang sama. Akses Docker memberikan kendali berprivilege terhadap host; hanya gunakan daemon dan kode yang tepercaya.

State lokal default berada di `~/.config/devps`; gunakan `--state-dir /absolute/path` **sebelum** subperintah untuk menggantinya. `setup --init-state` membuat direktori terakhir bila parent sudah ada dan aman. Direktori state harus milik pengguna dan privat. Perintah tersebut tetap mengembalikan BLOCKED karena tidak melengkapi setup host.

`secret create --workspace alpha --key password` meminta input tersembunyi pada terminal dan membuat file privat tanpa menimpa file lama. `secret status --workspace alpha --key password` memeriksa ketersediaan dan izin tanpa menampilkan nilai. Secret disimpan di `STATE_DIR/secrets/alpha/`, di luar Git; perintah menolak path dan direktori yang tidak aman. Untuk operasi Odoo yang memakai template, buat dan pilih secret berformat `postgres-env` seperti dijelaskan berikut.

Untuk menghasilkan file environment database yang dipakai template Compose, gunakan `secret create --workspace alpha --key db_env --format postgres-env`. Input harus terdiri dari 16–256 huruf, angka, underscore atau hyphen. File ini tetap privat, tetapi nilainya akan terlihat bagi pengguna yang berwenang mengakses metadata container pada daemon Docker jika layanan dijalankan. `docker compose config` tanpa `-q` juga dapat mencetak nilai tersebut; jangan simpan atau bagikan output-nya. Template memeriksa izin saat dibuat, sedangkan Compose membaca kembali file saat dijalankan sehingga izin dan identitas secret harus diperiksa kembali sebelum setiap operasi.

## Setup dan workspace

`doctor` memeriksa Ubuntu, binary Docker/Compose dan akses daemon secara awal. `setup` tanpa opsi menampilkan preview read-only. `setup --preview --network devps-alpha` juga memeriksa konflik nama jaringan, kapasitas disk, SSH dan firewall secara terbatas. Tambahkan `--proxy` atau `--ai` untuk melihat status komponen opsional. Pemeriksaan ini tidak memasang software atau memodifikasi SSH/firewall.

Pembuatan satu jaringan baru tersedia hanya melalui target dan konfirmasi eksplisit:

```text
./.devps/devps-cli setup --apply-network devps-alpha \
  --daemon-socket unix:///run/docker.sock --daemon-id DAEMON_ID \
  --trust-daemon --confirm-network devps-alpha
```

Ganti `DAEMON_ID` dengan ID daemon yang telah diperiksa operator. Jaringan yang sudah ada tidak dipakai ulang atau dihapus. CLI menulis jurnal privat sebelum mencoba membuat jaringan dan melaporkan hasil yang tidak pasti sebagai parsial. Daemon ID dan nama jaringan bukan bukti kepemilikan. Perintah tetap mengembalikan BLOCKED karena keseluruhan setup belum diverifikasi.

`init` dapat mencatat target **layanan yang sudah ada** setelah operator memeriksa workspace, daemon dan ID lengkap setiap container. Contohnya:

```text
./.devps/devps-cli init --workspace alpha \
  --daemon-socket unix:///run/docker.sock --daemon-id DAEMON_ID \
  --container-id FULL_CONTAINER_ID --container-id FULL_DATABASE_CONTAINER_ID \
  --trust-daemon --confirm-workspace alpha
```

Pendaftaran tidak menimpa catatan, tidak membuat layanan, dan belum membuktikan hubungan container dengan kode, database, filestore atau secret. Karena itu inisialisasi lengkap tetap BLOCKED. `workspace status --workspace alpha --daemon-socket unix:///run/docker.sock` memeriksa ulang identitas terdaftar, tanpa mengklaim kesiapan atau kepemilikan. Pendaftaran yang menggunakan state directory berbeda tidak saling memeriksa konflik; alias bind mount ke subdirektori juga belum dapat dibuktikan terpisah. `workspace remove --workspace alpha` menampilkan target dan tetap BLOCKED karena kepemilikan resource belum dapat dibuktikan; pemeriksaan manual diperlukan dan tidak ada konfigurasi atau data yang dihapus.

Pemeriksaan status dapat ditambah `--evidence-file /path/expected.json` untuk membandingkan metadata layanan dengan deklarasi nonrahasia operator. Dokumen JSON harus memuat `daemon_id`, `endpoint`, `project`, `database`, dan daftar `services`. Setiap layanan memuat `name`, `container_id` lengkap, `image_id` berbentuk `sha256:` diikuti 64 karakter hex, `networks`, dan `mounts`; setiap mount memuat `purpose` (`code`, `database`, `filestore`, atau `secret`), `type` (`bind` atau `volume`), `source`, `target`, dan `read_only` boolean. Deklarasikan ketiga mount code/database/filestore dan seluruh mount serta jaringan yang diharapkan; container harus cocok dengan registrasi dan mount code harus cocok dengan path workspace. Pemeriksaan membaca metadata terpilih tanpa mencetak environment container atau path mount. Hasil yang cocok tetap tidak membuktikan isi secret, identitas database aktif, kepemilikan, kesiapan, atau isolasi jaringan. Adapter ini belum diuji terhadap layanan Odoo/PostgreSQL nyata.

Tambahkan `--check-readiness` bersama `--daemon-socket` dan `--use-template --secret-key db_env` atau `--evidence-file` untuk memeriksa PostgreSQL, hubungan DNS database, keberadaan database, status modul `base`, dan port TCP Odoo 8069. Status OBSERVED hanya melaporkan hasil pemeriksaan tersebut; port yang terbuka tidak membuktikan aplikasi Odoo siap atau menggunakan database yang benar. Perintah tetap mengembalikan status 2 dan pemeriksaan belum diuji pada layanan nyata.

Untuk workspace yang menggunakan template ini dan telah didaftarkan, `workspace start` dan `workspace stop` tersedia dengan target dan otorisasi eksplisit:

```text
./.devps/devps-cli workspace start --workspace alpha \
  --daemon-socket unix:///run/docker.sock --use-template --secret-key db_env \
  --trust-daemon --confirm-workspace alpha
```

Ganti `start` dengan `stop` untuk menghentikan layanan. Gunakan `odoo start` atau `odoo stop` dengan opsi yang sama untuk hanya mengubah container Odoo. `--use-template` membaca ulang template privat, memeriksa secret dan image yang dipin, lalu menyusun metadata yang diharapkan; sebagai alternatif gunakan `--evidence-file /path/expected.json` tanpa `--use-template` dan `--secret-key`. Perintah memeriksa kedua ID yang didaftarkan, image, jaringan dan mount yang dinyatakan, serta mengharuskan volume dan lokasi sesuai template `devps-alpha`. Start workspace menjalankan PostgreSQL dan memeriksa `pg_isready` sebelum memulai Odoo; stop menggunakan urutan sebaliknya. Kegagalan setelah perubahan dilaporkan sebagai PARTIAL; tidak ada penghapusan otomatis. Perintah-perintah ini belum diuji terhadap layanan nyata dan hasil suksesnya tidak membuktikan kesiapan Odoo atau identitas database aktif.

Untuk menyiapkan template Compose tanpa membuat layanan, gunakan `init --workspace alpha --template --secret-key db_env --odoo-image odoo:13.0@sha256:DIGEST --postgres-image postgres:10@sha256:DIGEST`, dengan masing-masing `DIGEST` diganti digest 64 karakter hex dari image tepercaya yang sudah diverifikasi operator. Template dibuat sekali di state directory dan tidak membuka port host secara default. Sintaks Compose telah diuji dengan data sintetis, tetapi image, inisialisasi database, konflik resource dan kesiapan layanan belum diverifikasi; jangan menganggap template sebagai workspace yang siap berjalan.

Setelah template dan secret dibuat, workspace baru dapat dibuat dengan:

```text
./.devps/devps-cli init --create --workspace alpha --secret-key db_env \
  --daemon-socket unix:///run/docker.sock --daemon-id DAEMON_ID \
  --trust-daemon --trust-code --confirm-workspace alpha --start
```

Ganti `DAEMON_ID` dengan identitas daemon tepercaya. Opsi `--start` bersifat opsional. CLI memeriksa konflik registrasi yang terlihat pada state directory, memakai image yang sudah tersedia secara lokal, membuat jaringan baru serta dua volume anonim baru, dan mencatat ID resource dalam jurnal privat sebelum serta sesudah setiap langkah. CLI memeriksa metadata image, mount dan ID jaringan sebelum registrasi; password diteruskan melalui environment proses Docker, bukan argumen. Akses Docker atau proses berprivilege tetap dapat melihatnya. Nama dan label bukan bukti kepemilikan. Bila hasil suatu langkah tidak pasti, status PARTIAL dan resource yang mungkin sudah dibuat dipertahankan untuk pemeriksaan manual; jurnal menghalangi percobaan ulang yang dapat membuat duplikat. Jangan menghapus resource hanya berdasarkan jurnal atau nama.

Hasil CREATED berarti resource baru didaftarkan, dan `services_started` menunjukkan apakah perintah start selesai; keduanya belum membuktikan kesiapan Odoo atau inisialisasi database. `odoo init` tetap merupakan langkah terpisah untuk database baru. Perintah `init --create` dan layanan yang dihasilkannya belum diuji pada daemon Docker nyata, sehingga hasil operasional tetap belum diverifikasi. Registrasi dalam state directory berbeda dan alias bind mount ke subdirektori masih memerlukan perhatian operator.

Instalasi atau pembaruan addon yang berada langsung di root path workspace tersedia untuk layanan yang telah didaftarkan dan sesuai template. Perintah Odoo menggunakan konfigurasi kosong dan parameter database, data directory, serta addons path yang ditentukan CLI; nilai dari konfigurasi bawaan container tidak diterapkan pada perintah ini:

```text
./.devps/devps-cli odoo install --workspace alpha --module nama_addon \
  --daemon-socket unix:///run/docker.sock --use-template \
  --secret-key db_env --trust-daemon --trust-code --confirm-workspace alpha
```

Gunakan `update` untuk addon yang sudah terpasang, atau tambahkan `--preview` tanpa opsi lifecycle untuk hanya memeriksa manifest. CLI memeriksa identitas layanan dan volume, kesiapan PostgreSQL, serta resolusi host `db` dari container Odoo sebelum operasi. Password dibaca dari file privat dan diberikan ke proses Docker melalui environment, bukan argumen; pengguna dengan akses Docker dan proses berprivilege tetap dapat melihatnya. Log proses Odoo tidak ditampilkan. Jika perintah selesai dan status modul teramati `installed`, hasil tetap PROVISIONAL karena asal addon yang dimuat belum dibuktikan secara independen. Jika pemeriksaan setelah operasi gagal, hasil PARTIAL dan perubahan database mungkin sudah terjadi. Operasi ini belum diuji terhadap Odoo/PostgreSQL nyata.

`odoo shell` menerima opsi target, secret, dan trust yang sama tanpa `--module`, serta memerlukan terminal interaktif. Shell dijalankan pada database yang ditentukan setelah pemeriksaan target; perintah yang dimasukkan pengguna dapat mengubah data. Jika shell gagal setelah dibuka, CLI melaporkan PARTIAL karena perubahan mungkin telah terjadi. Jalur ini belum diuji terhadap Odoo nyata.

`odoo debug` memakai opsi yang sama seperti shell dan berjalan di terminal foreground. Database harus sudah terinisialisasi dan image Odoo harus menyediakan `debugpy`; CLI tidak memasangnya. Debugger mendengarkan `127.0.0.1:5678` di container dan menunggu klien; Odoo memakai `127.0.0.1:8070` dengan cron dinonaktifkan. Port diperiksa sebelum start, tetapi dapat dipakai proses lain antara pemeriksaan dan start. Proses debug dapat mengubah database; penghentian atau kegagalan dilaporkan PARTIAL jika perubahan atau status proses tidak pasti.

Untuk meneruskan koneksi debugger dari terminal SSH kedua, gunakan:

```text
./.devps/devps-cli odoo debug-forward --workspace alpha \
  --daemon-socket unix:///run/docker.sock --use-template --secret-key db_env \
  --trust-daemon --trust-code --confirm-workspace alpha \
  --debug-port 5678 --local-port 15678
```

Pada VS Code Remote SSH, debugger dapat diarahkan ke `127.0.0.1:15678` pada VPS, dengan pemetaan kode workspace ke `/mnt/extra-addons` di container. Untuk klien pada komputer lokal, gunakan port forwarding SSH atau VS Code ke port loopback VPS tersebut. `--debug-port 8070` meneruskan HTTP proses debug; `--debug-port 8069` meneruskan HTTP layanan Odoo biasa. Tunnel menerima hingga delapan koneksi bersamaan dan berhenti dengan Ctrl+C. Debugger tidak memiliki autentikasi: pengguna lain pada VPS yang sama dapat mengakses port loopback saat tunnel dibuka dan menjalankan kode. Gunakan hanya pada host tepercaya, dan tutup tunnel setelah selesai. Perintah dan tunnel belum diuji terhadap Odoo/debugpy nyata; pemeriksaan atau exit code belum membuktikan bahwa debugger terpasang atau proses di container sudah berhenti.

`odoo init` menggunakan opsi target dan trust yang sama tanpa `--module`, ditambah `--confirm-database alpha_db`. Operasi hanya untuk database baru: CLI memeriksa bahwa database belum ada, membuat direktori filestore baru secara eksklusif, membuat database dengan `CREATE DATABASE`, lalu menginisialisasi modul `base`. Jika nama database atau filestore sudah dipakai, operasi tidak menimpa data tersebut. Kegagalan setelah percobaan pembuatan filestore dilaporkan sebagai PARTIAL dan resource yang telah dibuat dipertahankan; tidak ada cleanup otomatis. Hasil dengan status modul `base` teramati `installed` tetap PROVISIONAL sampai kesiapan dan asal kode dibuktikan. Implementasi ini belum diuji terhadap PostgreSQL/Odoo nyata.

## Tes dan restore

`odoo test --workspace alpha --module nama_addon --test-tags /nama_addon:TestClass.test_method --preview` menunjukkan rencana tes dan lingkungannya tanpa menjalankan tes. Selektor native yang didukung adalah addon, kelas dan metode; mode dapat dipilih dengan `--mode unit` atau `--mode integration`. Pemilihan file dengan `--test-file` diblokir karena runner acuan belum membuktikan pemetaan file.

Untuk menjalankan runner pada daemon yang dipercaya, hapus `--preview` dan nyatakan identitas serta kepercayaan secara eksplisit:

```text
./.devps/devps-cli odoo test --workspace alpha --module nama_addon \
  --test-tags /nama_addon:TestClass.test_method --daemon-socket unix:///run/docker.sock \
  --daemon-id DAEMON_ID --trust-daemon --trust-code --confirm-workspace alpha
```

Ganti `DAEMON_ID` dengan ID daemon yang telah diperiksa operator. Runner memerlukan skill `odoo-testcontainers` pada root workspace dan dapat membuat container, jaringan, image hasil build dan laporan ringkas; kode addon, dependensi, image dan daemon harus tepercaya. Mode integration menggunakan database sementara; mode unit tidak menerima `--test-tags`. Daemon ID bukan autentikasi dan endpoint dapat berubah setelah diperiksa. Ringkasan runner, selector dan cleanup belum diverifikasi secara independen: `UNKNOWN_ERROR` tetap provisional, bukan PASS, dan CLI mengembalikan status 2. Eksekusi baru ini belum diuji terhadap Docker nyata.

`odoo restore --workspace alpha --source-file /absolute/backup.zip --preview` memeriksa format ZIP lokal secara read-only, tanpa memulihkan database atau filestore. Tambahkan `--sealed-snapshot` untuk memeriksa salinan anonim yang dikunci terhadap penulisan, dengan batas 128 MiB.

Untuk menyiapkan file sebelum restore, ganti `--preview` dengan `--stage --confirm-stage`. CLI memeriksa snapshot tersegel, struktur ZIP, kapasitas, serta membuat direktori staging baru yang privat di state directory di luar Git. Database dump dan filestore ditulis sebagai data sensitif ke disk; file lengkap atau parsial dipertahankan dan tidak dibersihkan otomatis. Batas ZIP sumber default 128 MiB dapat dinaikkan dengan `--max-backup-mib` sampai 2048 MiB; sesuaikan dengan kapasitas memori dan swap VPS. Total isi ZIP tetap dibatasi 2 GiB. Status STAGED hanya berarti file disiapkan, bukan database dipulihkan; proses tetap mengembalikan status 2 karena restore belum selesai.

Staging baru mencatat workspace, database dan checksum setiap file dalam jurnal privat. Untuk memeriksa file yang tercatat, jalankan `odoo restore --workspace alpha --verify-stage restore-ID`, dengan `restore-ID` dari hasil staging. Pemeriksaan ini mendeteksi ketidakcocokan target, perubahan file yang tercatat dan file tambahan, tetapi tidak mengautentikasi jurnal terhadap pengguna yang dapat mengubahnya atau membuktikan kesiapan restore. Staging versi lama tanpa jurnal versi 2 tidak dapat diverifikasi dengan perintah ini. Status VERIFIED hanya berlaku pada pemeriksaan tersebut; perintah tetap mengembalikan status 2 karena restore belum dilakukan.

Preview juga dapat membaca backup yang sudah ada dari sumber SSH yang diotorisasi:

```text
./.devps/devps-cli odoo restore --workspace alpha --preview \
  --source-host host.example --source-user odoo --source-path /backups/backup.zip \
  --known-hosts /home/user/.ssh/known_hosts --trust-source
```

SSH memakai host key yang sudah tepercaya, tanpa prompt atau shell remote, dan membatasi backup pada 128 MiB secara default. SFTP dapat mengikuti symlink di server; gunakan akun dan server yang aksesnya dibatasi ke sumber yang memang diotorisasi. Salinan anonim lokal menggunakan memori, dapat menambah tekanan memori serta dapat tersimpan di swap atau core dump; ia tidak melindungi data dari administrator. Pastikan kapasitas dan kebijakan data sensitif VPS sesuai sebelum menggunakan preview. Metadata file yang tetap tidak membuktikan backup konsisten. Transfer dan penolakan host key salah telah diuji terhadap server SSH lokal sementara dengan data sintetis; ini belum memverifikasi instance sumber Anda. Preview bukan bukti kompatibilitas penuh atau otorisasi sumber. Restore sesungguhnya, pembuktian isolasi jaringan dan penonaktifan integrasi keluar masih dalam pengembangan.

## Verifikasi pengembangan

Jalankan `python3 -m unittest discover -s .devps/tests -q`. Tes menggunakan file sementara dan adapter palsu; hasilnya tidak membuktikan bahwa Docker, Odoo, SSH, VS Code atau isolasi jaringan bekerja pada VPS nyata. Tidak ada penghapusan resource otomatis dalam CLI ini.
