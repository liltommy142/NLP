Lab 01 | Text recognition on the OPRB test set

Read output/pdf/Lab01_OPRB_Report.pdf for the submitted report. The matching
editable document is output/word/Lab01_OPRB_Report.docx.

Checking the results offline
----------------------------
Extract the archive, open a terminal in the directory containing this file and
run the following command with Python 3.12:

    python package_submission.py --verify

This requires only the Python standard library. It checks page counts, unique
identifiers, shared reference transcripts, agreement on the comparison sets
and the four summary tables. To recompute CER, WER, token precision, recall and
F1 from every saved prediction/reference pair as well, install jiwer==4.0.0 and
run:

    python package_submission.py --verify --rescore

The six metric columns are page averages. CER, WER, precision, recall and F1
are fractions in the CSVs; multiply by 100 for the percentages in the report.
The latency column is seconds per image. Training, downloads, an API key and a
GPU are unnecessary for these offline checks.

Files and comparison sets
-------------------------
tables/main_common_metrics.csv contains the overall, placement and pooled
occlusion-type metrics for docTR, EasyOCR, RapidOCR, Qwen-OCR and Flash on
their 8,992 shared successful pages. main_common_page_ids.csv lists those IDs.
The five systems attempted the same 9,000 test images. Failed rows remain in
the per-model exports; the 6 and 8 API failures are reflected in coverage.

tables/five_local_pilot_metrics.csv compares docTR, EasyOCR, RapidOCR,
Florence-2-base and Qwen3-VL-2B on the same 10 pages (5 per placement).
It includes each model's overall and placement-specific means.
five_local_pilot_pages.csv identifies the pages and provides every model's
individual scores. The OCR rows are drawn from the original full runs.

results/five-model-full/{doctr,easyocr,rapidocr} contains the three full local
runs. results/alibaba-full and results/alibaba-qwen3.8-flash-full contain the
hosted OCR and Flash runs. Each model folder includes its input settings,
per-page prediction and reference, elapsed time, metrics, and subgroup means
over that model's own successful pages. These subgroup means can differ from
the common-set results. A density of "unknown" means the filename provides
no numerical density. API usage.json contains estimated charges.

results/vlm-replacements/{florence-native,qwen3,paddlevl} and
results/five-model-smoke/smolvlm contain the small local pilot runs. SmolVLM
and PaddleOCR-VL are supplementary candidate trials. The SmolVLM table also
identifies the ten inputs used by the pilot runner.

Running inference again
-----------------------
OPRB test imagery and pretrained weights can be downloaded by the inference
scripts. Use a fresh working directory and copy the three benchmark scripts,
requirements.txt and, for candidate trials, the pilot input file
results/five-model-smoke/smolvlm/per_image_results.csv into the same relative
locations. This preserves the submitted outputs while new runs save to their
own results directory.

The local runs used Windows, Python 3.12, a GeForce RTX 4060 Ti for docTR,
EasyOCR and the two Transformers VLMs, and CPU ONNX Runtime for RapidOCR.
Install a CUDA-enabled PyTorch and matching torchvision (the recorded versions
were torch 2.11.0+cu128 and torchvision 0.26.0+cu128), then the project
requirements. The Transformers trials used transformers 4.57.6. Individual
run settings and package versions, where recorded, are in config.json.

    python -m pip install -r requirements.txt
    python benchmark.py --model doctr --run five-model-full --limit 0
    python benchmark.py --model easyocr --run five-model-full --limit 0
    python benchmark.py --model rapidocr --run five-model-full --limit 0
    python benchmark_vlm_candidates.py florence
    python benchmark_vlm_candidates.py qwen3

The optional PaddleOCR-VL pilot used a separate Paddle environment with
paddlepaddle-gpu 3.2.1, paddleocr 3.5.0 and paddlex 3.5.2.

Hosted inference requires a Singapore pay-as-you-go Model Studio account.
Set DASHSCOPE_API_KEY in your local terminal, then use the commands below.
These commands send images to Alibaba and can incur charges. Model aliases
and service availability can change. The verification commands above operate
entirely on the saved results.

    python benchmark_alibaba.py --model ocr --workers 9 --limit 0
    python benchmark_alibaba.py --model flash --workers 9 --limit 0

Input archives: https://huggingface.co/datasets/kpurkayastha/OPRB
Both input placement groups come from the test split. The local folder layout
created by benchmark.py is data/{text,nontext}/{img,gt}.
