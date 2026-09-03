"""Kirim ulang daftar dosen ke Web Scheduling secara manual dan idempotent."""
from app.direktori_web import sinkronkan


if __name__ == "__main__":
    result = sinkronkan()
    print(
        f"{result.get('status', 'selesai')}: {result.get('recordCount', 0)} dosen, "
        f"snapshot {result.get('snapshotId', '-')[:12]}"
    )
