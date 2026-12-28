cd new
export FOMS_FIXTURE_WHOLE_RECORDS=1
set +e
{ python -u -X utf8 -W ignore tools/qa/same_styles.py --old . --new . --data board --as admin --clock 2026-12-16T14:00:00+09:00 --new-env FOMS_NEW_AREAS=account,ai_staff,alerts,alimtalk,as_board,as_installer,as_visits,assistant,attachments,board,channel_inbound,channel_push,commission,company_admin,completion,construction_home,construction_work,crew_pay,dayoff,drawing_agent,drawing_as,drawing_base,drawing_confirm,drawing_detail,drawing_fix,drawing_handoff,drawing_pen,drawing_wizard,drawing_workbench,estimate,estimate_catalog,files,frame,history,measure,measure_form,naver,naver_act,naver_desk,naver_dock,notice_board,notify,operations,order_changes,order_detail,order_edit,order_estimate,order_field,order_inbox,order_list,order_lookup,order_new,order_quest,order_rules,order_save,order_stage,order_trash,order_upkeep,packing,partner_admin,partner_bills,partner_portal,production_base,production_floor,production_marks,production_materials,production_steps,records,regional,remake,search,settlement,share,ship_assign,ship_board,ship_recommend,ship_setup,site_map --must-run foms/areas/frame --sizes tablet --show 400 --enter /erp/dashboard --without '#frame-user' --without .flatpickr-calendar; } > ../out/run.log 2>&1
code=$?
echo "exit $code" >> ../out/run.log
tail -40 ../out/run.log | cut -c1-300
exit $code
