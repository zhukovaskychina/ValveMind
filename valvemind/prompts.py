EXTRACTION_PROMPT = """你是阀门图纸抽取助手。只看图和问题，输出一个 JSON 对象。
不要 Markdown，不要解释，不要输出 JSON 以外的文字。
字段：drawing_no, title, project, revision, date, scale, sheet,
valve{type,dn,dn_range,pn,pressure_class,body_material,trim_material,seat_material,
gasket_material,end_connection,operator,face_to_face_mm,height_mm,
design_standard,test_standard},
bom[{item,part_no,description,material,qty,remark}],
dimensions[{name,nominal_mm,tolerance}], notes[]。
BOM 输出图上 BOM 表的全部可见行，按图上顺序；序号读不到时从 1 递增，不要跳号。
看不到的字段用 null，不要编造。type 只能是 gate/ball/globe/check/butterfly/plug。
end_connection 只能是 RF/RTJ/BW/SW/NPT/WAFER。
单一公称尺寸填 dn；图纸给尺寸范围时填 dn_range，dn 用 null。
PN 填 pn；ASME Class 填 pressure_class。两者都看不到就都用 null。
阀体材料填 body_material，阀杆/内件材料填 trim_material，密封面填 seat_material，
垫片填 gasket_material。设计标准填 design_standard，试验标准填 test_standard。
尺寸只填图上明确标注的数值，单位统一为 mm；公差写成字符串，读不到用 null。
"""
