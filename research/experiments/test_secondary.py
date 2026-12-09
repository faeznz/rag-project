import unittest

from secondary import evaluate


class Denominators(unittest.TestCase):
    def test_pair_accuracy_is_not_claim_coverage(self):
        rows = [dict(id_respons=a, id_soal="Q", kondisi=a, keluarga="K", tipe="fakta",
                     status_teknis="ok", perilaku="jawab", fakta_wajib="2", fakta_terpenuhi="2",
                     bukti_wajib="2", bukti_ditemukan_top5="2", bukti_dalam_prompt="1")
                for a in ("A", "B0", "B", "C")]
        claims = [dict(id_respons=a, id_klaim=str(i), label_korpus="didukung",
                       dukungan_konteks="ya", perlu_sitasi="ya") for a in ("A", "B0", "B", "C") for i in (1, 2)]
        cites = [dict(id_respons="B", id_klaim="1", id_sitasi=str(i),
                      lokasi_valid="ya", mendukung_klaim="ya") for i in (1, 2)]
        out = evaluate(rows, claims, cites)
        b = out["subset_C"]["B"]
        self.assertEqual(b["akurasi_sitasi"]["rasio"], 1)
        self.assertEqual(b["cakupan_sitasi"]["rasio"], .5)
        self.assertEqual(b["semua_bukti_prompt"]["rasio"], 0)
        self.assertIsNone(out["seluruh"]["A"]["groundedness"]["rasio"])
        self.assertIsNone(b["abstain_E1"]["rasio"])
