# apps/solver — CP-SAT

Mesin penjadwalan. Bukan servis: dipanggil sebagai pustaka oleh `apps/api`, lewat
`penjadwal.solver.selesaikan(data)`. Rencana lama menjadikannya FastAPI di port 8001;
itu tidak pernah dibangun dan tidak dibutuhkan selama keduanya satu proses.

```
penjadwal/solver.py     model CP-SAT: 9 aturan keras, 2 lunak di fungsi objektif
penjadwal/pemeriksa.py  pemeriksa independen, ditulis tanpa berbagi kode dengan solver
penjadwal/bench.py      ukur waktu, kelonggaran periode, dan memori
```

`pemeriksa.py` yang membuat perubahan di sini bisa dipercaya: ia memeriksa hasil solver
terhadap aturan yang sama tanpa memakai satu baris pun kodenya. **Jangan pernah mengubah
keduanya sekaligus** — di situlah satu-satunya tempat kesalahan menghasilkan jadwal yang
terlihat benar dan tidak.

```bash
python -m penjadwal.solver     # uji sendiri
python -m penjadwal.bench      # 437 mahasiswa: 44 detik, 398 MB, OPTIMAL
```
