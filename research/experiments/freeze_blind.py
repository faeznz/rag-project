"""Buat rilis soal tanpa sumber, dengan ID yang tetap cocok untuk telaah bukti."""
import csv
import json
from datetime import datetime, timezone

from engine import direct_question
from freeze200 import ARMS, BASE, BLIND, check_blind, load_batch, sha


# Ganti hanya bagian yang menunjuk dokumen; pertahankan fakta skenario.
CHANGES = {
    3: (' yang tercantum dalam tabel', ''),
    17: ('skema Lung-RADS mengharuskan kontrol enam bulanan terus-menerus', 'kontrol harus terus dilakukan setiap enam bulan'),
    54: ('digunakan BTS', 'digunakan'), 56: ('BTS menyarankan surveilans radiologis rutin', 'surveilans radiologis rutin dianjurkan'),
    61: ('Bagaimana BTS menyarankan menilai', 'Bagaimana cara menilai'), 64: ('bermakna BTS', 'bermakna'),
    66: (' menurut BTS', ''), 69: ('BTS menetapkan satu pilihan wajib', 'ada satu pilihan wajib'),
    71: ('rekomendasi BTS', 'rekomendasi tindak lanjut'), 77: (' menurut BTS', ''),
    80: ('bagaimana BTS menimbang', 'bagaimana menimbang'), 82: ('ordinal BTS', 'ordinal'),
    90: ('BTS tetap menyarankan biopsi rutin', 'biopsi rutin tetap dianjurkan'),
    93: ('apakah BTS lebih menyukai pendekatan torakoskopi berbantuan video atau operasi terbuka', 'mana yang lebih dianjurkan: torakoskopi berbantuan video atau operasi terbuka'),
    99: ('Apa sikap BTS terhadap kortikosteroid inhalasi sebagai tata laksana', 'Apakah kortikosteroid inhalasi dianjurkan untuk'),
    106: ('direkomendasikan BTS', 'direkomendasikan'), 111: (' setelah membaca koreksi BTS', ''),
    113: ('koreksi BTS mewajibkan CT tindak lanjut', 'CT tindak lanjut wajib dilakukan'),
    114: ('bagaimana koreksi BTS menggambarkan kekuatan dan konsistensi bukti yang tersedia', 'seberapa kuat dan konsisten bukti yang tersedia'),
    118: ('tabel Fleischner', 'tabel untuk nodul insidental'), 152: (' menurut batas cakupan pedoman', ''),
    159: ('protokol ESTI', 'protokol skrining nodul paru'), 163: ('bagaimana ESTI menyarankan mengklasifikasikannya', 'bagaimana mengklasifikasikannya'),
    168: (' menurut ESTI', ''), 184: ('apakah tabel menganjurkan skrining tahunan atau evaluasi lebih lanjut', 'mana yang dianjurkan: skrining tahunan atau evaluasi lebih lanjut'),
    187: ('Bagaimana tabel menempatkan hasil ini', 'Bagaimana menginterpretasikan hasil ini'),
    189: (' menurut ESTI', ''), 191: (' bila mengikuti baris nodul baru', ''), 193: (' menurut tabel tindak lanjut', ''),
    195: (' menurut kumpulan pedoman ini', ''), 196: ('yang diwajibkan pedoman ini', 'yang diwajibkan'),
    197: ('Menurut kumpulan pedoman ini, berapa', 'Berapa'), 198: (' yang ditetapkan dalam pedoman ini', ''),
    199: ('Berdasarkan pedoman yang tersedia saja, berapa', 'Berapa'), 200: (' menurut kelima dokumen ini', ''),
}


if __name__ == '__main__':
    original = BASE / 'soal.csv'
    items = []
    for q in load_batch(original):
        text = direct_question(q['pertanyaan'])
        change = CHANGES.get(int(q['id'][1:]))
        if change:
            old, new = change
            assert text.count(old) == 1, q['id']
            text = text.replace(old, new)
        items.append({'id': q['id'], 'pertanyaan': text})
    check_blind(items)
    BLIND.mkdir(exist_ok=False)
    path = BLIND / 'soal.csv'
    with path.open('x', newline='') as f:
        w = csv.DictWriter(f, ['id', 'pertanyaan'], lineterminator='\n')
        w.writeheader()
        w.writerows(items)
    (BLIND / 'freeze.json').write_text(json.dumps(dict(frozen_utc=datetime.now(timezone.utc).isoformat(),
        sha256_asal=sha(original), sha256_soal=sha(path), arms=ARMS, jumlah=len(items), penugasan=600,
        format='blind_v3'), indent=2) + '\n')
