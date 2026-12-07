"""Regresi untuk dua kegagalan yang mengubah kesimpulan ilmiah."""
import unittest

from analyze import analyze, summarize


class Penilaian(unittest.TestCase):
    def setUp(self):
        self.responses = [
            dict(id_respons=arm, id_soal="satu", keluarga="aturan_1", kondisi=arm,
                 tipe="skenario", status_teknis="ok", perilaku=behavior,
                 fakta_wajib="2", fakta_terpenuhi=hit)
            for arm, behavior, hit in (("A", "jawab", "1"), ("B0", "abstain", "0"),
                                       ("B", "jawab", "2"))
        ]
        self.claims = [
            dict(id_respons=arm, id_klaim=str(i), label_korpus=label)
            for arm, i, label in (("A", 1, "didukung"), ("A", 2, "bertentangan"),
                                  ("B", 1, "didukung"), ("B", 2, "didukung"))
        ]

    def test_no_claim_abstention_does_not_win(self):
        res = analyze(summarize(self.responses, self.claims), reps=10)
        self.assertEqual(res["kontras"]["B-A:klaim_bermasalah"]["estimasi_pp"], -50)
        self.assertIsNone(res["proporsi"]["B0"]["klaim_bermasalah"])
        self.assertEqual(res["proporsi"]["B0"]["lengkap_benar"], 0)
        self.assertEqual(res["kontras"]["B-B0:klaim_bermasalah"]["replikasi_tak_terdefinisi"], 10)

    def test_lost_assignment_is_not_an_abstention(self):
        with self.assertRaisesRegex(ValueError, "belum lengkap"):
            summarize([r for r in self.responses if r["kondisi"] != "B0"], self.claims)


if __name__ == "__main__":
    unittest.main()
