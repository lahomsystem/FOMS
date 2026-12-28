cd new
export W2_MUT=19:35
set +e
{ cp ../w2_twin_test.py tests/areas/frame/test_zz_w2_twin.py; python ../w2_mutate.py; } > ../out/run.log 2>&1
code=$?
echo "exit $code" >> ../out/run.log
tail -40 ../out/run.log | cut -c1-300
exit $code
