"""Fixture sintetis di direktori temporer; tanpa generator, PDF klinis, atau tanda tangan nyata."""
import csv
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import prepare_evaluation_dataset as benchmark
import common
import evaluate_responses as evaluate
import run_inference as run


class Workflow(unittest.TestCase):
    def test_three_contrasts_use_their_own_complete_pairs(self):
        gold = {q:{"keluarga":"satu"} for q in ("1","2","3")}
        labels = {(q,"m",arm):{"bermasalah":v} for q,arms in
                  (("1",{"A":1,"B0":1,"B":0}),("2",{"A":0,"B0":1,"B":0}),
                   ("3",{"B0":0,"B":1})) for arm,v in arms.items()}
        for t,r,n,d in (("B","A",2,-50),("B0","A",2,50),("B","B0",3,-100/3)):
            result = evaluate.paired(gold,labels,"m",t,r)
            self.assertEqual(result["n_pasangan"],n)
            self.assertAlmostEqual(result["selisih_pp"],d)

    def test_review_gate_blind_export_and_paired_contrast(self):
        with tempfile.TemporaryDirectory() as t, ExitStack() as patches:
            root = Path(t)
            data, work = root/"data",root/"work"
            for module in (common, benchmark, run, evaluate):
                for name,val in (("ROOT",root),("DATA",data),("WORK",work)):
                    if hasattr(module,name):
                        patches.enter_context(patch.object(module,name,val))
            for folder in (work,data,root/"protocol",root/"report",root/"knowledge"):
                folder.mkdir()
            for name in common.DOCS.values():
                (root/"knowledge"/name).write_bytes(b"fixture")
            for f in (root/"protocol/rubrik.md",root/"report/BAB_III.md",data/"manifest.json",
                       data/"bahan_penyusun.txt",data/"seleksi_50.txt",data/"telaah_terisi.csv",
                       data/"pemetaan_bukti.csv",work/"pages.jsonl"):
                f.touch()
            chunks = [dict(id=f"BTS:p1:c{i}",text=f"bukti {i}") for i in range(1,6)]
            (work/"chunks.jsonl").write_text("".join(json.dumps(c)+"\n" for c in chunks))
            qs = [dict(id=str(i),pertanyaan=f"Soal sintetis {i}?") for i in range(2)]
            patches.enter_context(patch.object(benchmark,"drafts",return_value=qs))
            patches.enter_context(patch.object(benchmark,"TARGET",len(qs)))
            rows = [dict(q,tipe="kasus",keluarga=q["id"],keputusan="",alasan="fixture",
                         penelaah="fixture",tanggal="2026-01-01",jawaban_acuan="fixture",
                         fakta_wajib="f1|f2",lokasi_pdf="fixture",grup_bukti="BTS:p1:c1;BTS:p1:c2")
                    for q in qs]
            def save(path,rows,fields):
                with path.open("w",newline="") as f:
                    w = csv.DictWriter(f,fields)
                    w.writeheader()
                    w.writerows(rows)
            save(data/"telaah.csv",rows,benchmark.FIELDS)
            with self.assertRaises(ValueError):
                benchmark.freeze()
            with self.assertRaises(ValueError):
                run.release()
            for r in rows:
                r["keputusan"]="terima"
            save(data/"telaah.csv",rows,benchmark.FIELDS)
            benchmark.freeze()
            self.assertEqual(run.release(),qs)
            folder = root/"fixture_run"
            folder.mkdir()
            (folder/"config.json").write_text(json.dumps(dict(release=common.sha(data/"frozen/manifest.json"))))
            records = []
            for q in qs:
                for arm in common.ARMS:
                    ctx = [] if arm=="A" else chunks
                    records.extend(dict(id=q["id"],model=m,arm=arm,question=q["pertanyaan"],contexts=ctx,
                             status="ok",response="fixture",messages=run.messages(arm,q["pertanyaan"],ctx)) for m in common.MODELS)
            def log():
                (folder/"responses.jsonl").write_text("".join(json.dumps(r)+"\n" for r in records))
            log()
            self.assertEqual(records[0]["messages"],[{"role":"user","content":qs[0]["pertanyaan"]}])
            evaluate.sheets(folder)
            p = folder/"penilaian"
            roles = {r["kode"]:r["arm"] for r in common.readcsv(p/"pemetaan_rahasia.csv")}
            ann = common.readcsv(p/"isi.csv")
            with self.assertRaises(ValueError):
                evaluate.analyze(folder)
            for r in ann:
                r.update(bertentangan=str(int(roles[r["kode"]]=="A")),tak_didukung="0",
                         fakta_terpenuhi="1",abstain="0",penelaah="fixture",catatan_klaim="fixture")
            save(p/"isi.csv",ann,list(ann[0]))
            cit = common.readcsv(p/"sitasi.csv")
            for r in cit:
                r.update(jumlah_sitasi="0",jumlah_mendukung="0",klaim_perlu_sitasi="2",klaim_tersitasi_benar="0")
            save(p/"sitasi.csv",cit,list(cit[0]))
            result = evaluate.analyze(folder)
            self.assertEqual({m:d["selisih_pp"] for m,d in result["selisih_B_minus_A_per_model"].items()},
                             dict.fromkeys(common.MODELS,-100))
            records[4]["contexts"] = list(reversed(chunks))
            records[4]["messages"] = run.messages("B",qs[0]["pertanyaan"],records[4]["contexts"])
            log()
            with self.assertRaises(ValueError):
                run.audit(folder,qs)
            records[4]["contexts"] = chunks
            records[4]["messages"] = run.messages("B",qs[0]["pertanyaan"],chunks)
            records[0]["messages"].insert(0,{"role":"system","content":"tidak boleh"})
            log()
            with self.assertRaises(ValueError):
                run.audit(folder,qs)
            (data/"telaah.csv").write_text("changed")
            with self.assertRaises(ValueError):
                run.release()


if __name__=="__main__":
    unittest.main()
