#!/bin/sh
# Aset model saja; tidak mengirim dokumen atau soal.
set -eu
cd "$(dirname "$0")/.."
get() {
    dir=".models/$1"
    mkdir -p "$dir"
    dst="$dir/$(basename "$4")"
    if [ ! -s "$dst" ]; then
        curl -fLsS --retry 2 --connect-timeout 15 --max-time 600 "https://huggingface.co/$2/resolve/$3/$4" -o "$dst.part"
        mv "$dst.part" "$dst"
    fi
}
embed() {
    for file in tokenizer.json onnx/model.onnx; do
        get e5 intfloat/multilingual-e5-small 614241f622f53c4eeff9890bdc4f31cfecc418b3 "$file"
    done
}
rank() {
    for file in tokenizer.json onnx/model_qint8_arm64.onnx; do
        get rerank cross-encoder/mmarco-mMiniLMv2-L12-H384-v1 1427fd652930e4ba29e8149678df786c240d8825 "$file"
    done
}
embed & a=$!
rank & b=$!
wait "$a" && wait "$b"
cd .models
shasum -a 256 -c ../experiments/models.sha256
