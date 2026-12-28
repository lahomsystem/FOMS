cd new
set +e
{ bash ../off_run.sh act_9.txt; } > ../out/run.log 2>&1
code=$?
echo "exit $code" >> ../out/run.log
tail -40 ../out/run.log | cut -c1-300
exit $code
