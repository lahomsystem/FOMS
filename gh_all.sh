export PYTHONUTF8=1
L=$(grep -v '^#' tools/qa/test_lists/core-guard.txt | tr '\n' ' ')
python -m pytest -q -p no:cacheprovider -m '' -n 4 $L 2>&1 | grep -E "^(FAILED|ERROR)|passed|failed" > ../out/kst.txt
TZ=UTC python -m pytest -q -p no:cacheprovider -m '' -n 4 $L 2>&1 | grep -E "^(FAILED|ERROR)|passed|failed" > ../out/utc.txt
cat ../out/kst.txt ../out/utc.txt
python -m ruff check .
python -W ignore -c "import app; print('APP_OK')"
