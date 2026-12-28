cd new
export TZ=Asia/Seoul
set +e
{ bash ../gh_all.sh; } > ../out/run.log 2>&1
code=$?
echo "exit $code" >> ../out/run.log
tail -40 ../out/run.log | cut -c1-300
exit $code
