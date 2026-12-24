cd new
export DATABASE_URL=sqlite:///:memory:
export SECRET_KEY=ci-secret-key
export FOMS_BASE_URL=https://foms.test
set +e
{ python -X utf8 ../oq3_mut.py; } > ../out/run.log 2>&1
code=$?
echo "exit $code" >> ../out/run.log
tail -40 ../out/run.log | cut -c1-300
exit $code
