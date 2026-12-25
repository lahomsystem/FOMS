import pathlib, subprocess, sys, re
R=pathlib.Path('/tmp/order-u1a/foms/areas/order_upkeep')
A,P,Q='service/retention_apply.py','service/retention_plan.py','queries/retention_plan.py'
B=[
(A,'live["count_sha256"] != approved_plan["count_sha256"]','False'),
(A,'live["exact_order_ids"] != sorted(int(x) for x in approved_plan["exact_order_ids"])','False'),
(A,'live["plan_sha256"] != approved_plan["plan_sha256"]','False'),
(A,'    wait_for_lock(session, _ADVISORY_LOCK_KEY)\n',''),
(A,'expected_version=plan["expected_count"],','expected_version=None,'),
(A,'        storage_targets=storage_targets,\n',''),
(A,'    _assert_same_as_approved(live, approved_plan)\n',''),
(A,'    if apply:\n','    if not apply:\n'),
(A,'batch_size=batch_size, now=now)\n    return','batch_size=500, now=now)\n    return'),
(A,'max(1, batch_size)','batch_size'),
(A,'        "orders",\n        *(table','        *(table'),
(A,'            unlink_orders(session, table, column, chunk)','            pass'),
(A,'            delete_children(session, table, column, chunk)','            pass'),
(A,'if deleted != len(order_ids)','if False'),
(P,'parsed < cutoff','parsed <= cutoff'),
(P,'if retention_days < 0','if retention_days < -1'),
(P,'    if order is None:\n        return None\n','    if order is None:\n        order = {}\n'),
(P,'for a in attachment_rows(session, order_id)','for a in attachment_rows(session, order_id)[:1]'),
(P,'cache_name("delete_retention_apply")','cache_name("delete_retention")'),
(Q,'WHERE id = ANY(:ids) AND deleted_at IS NOT NULL','WHERE id = ANY(:ids)'),
(Q,'WHERE deleted_at IS NOT NULL ORDER BY id','WHERE deleted_at IS NOT NULL ORDER BY id DESC'),
(Q,'category, "','category AS category, "'),
(Q,'SET {column} = NULL','SET {column} = {column}'),
]
for i,(f,a,b) in enumerate(B):
    p=R/f; s=p.read_text(encoding='utf-8')
    if s.count(a)!=1: print(i,'글자 수',s.count(a),a[:50]); continue
    try:
        p.write_text(s.replace(a,b),encoding='utf-8')
        r=subprocess.run([sys.executable,'-m','pytest','-q','--tb=no','-p','no:cacheprovider','tests/areas/order_upkeep/test_same_u1a.py'],cwd='/tmp/order-u1a',capture_output=True,text=True)
        print(i,r.returncode,r.stdout.strip().splitlines()[-1],'|',a.strip()[:55],flush=True)
    finally: p.write_text(s,encoding='utf-8')
