python -m pytest -q -p no:cacheprovider -m '' -n 4 -rfE $(tr -d '\r' < ../cand.txt | tr '\n' ' ') > ../out/all.txt 2>&1
grep -E "^(FAILED|ERROR) " ../out/all.txt | cut -c1-240
tail -n 3 ../out/all.txt | grep -E "passed|failed"
