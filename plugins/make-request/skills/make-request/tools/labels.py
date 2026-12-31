import re
# 화면 문구. 언어별로 한 곳에서 관리한다. 값(요청 내용 등)은 데이터 파일이 언어별로 따로 갖는다.
LANGS = ('Kor', 'Jpn', 'Eng', 'Chn')
FONT = {'Kor': 'Malgun Gothic', 'Jpn': 'Yu Gothic', 'Eng': 'Arial', 'Chn': 'Microsoft YaHei'}
_T = {
 # 시트
 's_home': ('한눈에', 'ひと目で', 'Overview', '总览'),
 's_done': ('완료', '完了', 'Done', '已完成'),
 's_wip': ('진행 중', '進行中', 'In progress', '进行中'),
 's_rest': ('시작 전·안 함', '未着手・対応なし', 'Not started, dropped', '未开始·不做'),
 's_req': ('요청 대장', '要望台帳', 'Request log', '需求台账'),
 's_app': ('적용 내역', '適用履歴', 'Changes', '实施记录'),
 's_rel': ('배포 이력', 'リリース履歴', 'Releases', '发布记录'),
 's_qa': ('문의·회신', '問合せ・回答', 'Questions', '询问与答复'),
 's_guide': ('안내', '説明', 'Guide', '说明'),
 # 단계
 'st_done': ('완료', '完了', 'Done', '已完成'),
 'st_wip': ('진행 중', '進行中', 'In progress', '进行中'),
 'st_todo': ('시작 전', '未着手', 'Not started', '未开始'),
 'st_no': ('안 함', '対応なし', 'Dropped', '不做'),
 'sub_done': ('실제 쓰는 곳까지 반영했다', '実際に使う所まで反映済み', 'Reached where it is used', '已上线到实际使用处'),
 'sub_wip': ('만들었거나 답을 기다린다', '作成済み、または回答待ち', 'Built, or waiting for an answer', '已实现或等待答复'),
 'sub_todo': ('우선순위 답이 없다', '優先順位の回答待ち', 'No priority decided yet', '尚未确定优先级'),
 'sub_no': ('요청자 답에 따라 만들지 않는다', '要望者の回答により対応しない', 'Not needed, per the requester', '按需求方答复不做'),
 # 상태
 'live': ('정식 반영', '正式反映', 'Live', '正式上线'),
 'ops': ('운영 반영', '運用反映', 'In operation', '运营已上线'),
 'trial': ('시험 반영', '試験反映', 'In trial', '试用中'),
 'data': ('자료 대기', '資料待ち', 'Waiting for data', '等待资料'),
 'answer': ('답변 대기', '回答待ち', 'Waiting for answer', '等待答复'),
 'build': ('구현 필요', '実装必要', 'To build', '待实现'),
 'todo': ('미착수', '未着手', 'Not started', '未开始'),
 'check': ('확인 필요', '確認必要', 'To verify', '待确认'),
 'no': ('하지 않음', '対応しない', 'Dropped', '不做'),
 'd_live': ('최종 사용자가 쓰는 곳까지 나갔다', 'エンドユーザーが使う所まで届いた', 'Reached end users', '已到达最终用户'),
 'd_ops': ('운영 시스템에 들어갔다. 사용자 쪽 갱신이 필요 없다', '運用システムに入った。利用者側の更新は不要', 'In the running system, no user update needed', '已进入运营系统，用户侧无需更新'),
 'd_trial': ('시험판에만 있다. 정식 반영은 다음 차례다', '試験版のみ。正式反映は次回', 'Only in the trial version so far', '仅在试用版，正式上线待下次'),
 'd_data': ('구현은 끝났고 값이 없어 아직 쓰이지 않는다', '実装済みで、値がなくまだ使えない', 'Built, but unused until the values arrive', '已实现，缺少数据尚未使用'),
 'd_answer': ('답이 있어야 만들거나 끝낼 수 있다', '回答があれば作成・完了できる', 'Needs an answer to build or finish', '需要答复才能实现或完成'),
 'd_build': ('답을 받았고 담당자가 만들 차례다', '回答済みで担当者が作る番', 'Answered, the owner builds next', '已答复，轮到负责人实现'),
 'd_todo': ('요청은 받았고 시작하지 않았다', '要望は受領、未着手', 'Received, not started', '已收到，未开始'),
 'd_check': ('자료만으로 상태를 단정할 수 없다', '資料だけでは状態を断定できない', 'Records alone cannot settle the status', '仅凭资料无法判断状态'),
 'd_no': ('요청자 답에 따라 만들지 않는다', '要望者の回答により対応しない', 'Not needed, per the requester', '按需求方答复不做'),
 # 차례
 'owner': ('담당자', '担当者', 'Owner', '负责人'),
 'requester': ('요청자', '要望者', 'Requester', '需求方'),
 'both': ('양쪽', '双方', 'Both', '双方'),
 'none': ('없음', 'なし', 'None', '无'),
 # 한눈에
 'h_title': ('사용자 요청, 어디까지 왔나', 'ユーザー要望の進捗', 'Where user requests stand', '用户需求进展'),
 'h_sub': ('요청을 완료·진행 중·시작 전·안 함으로 나눴다. 번호를 누르면 요청 대장의 그 줄로 간다.', '要望を完了・進行中・未着手・対応なしに分けた。番号を押すと台帳の該当行へ移動する。', 'Requests split into done, in progress, not started and dropped. Click a number to open its row in the log.', '需求分为已完成、进行中、未开始、不做。点击编号跳到台账对应行。'),
 'as_of': ('기준일', '基準日', 'As of', '基准日'),
 'rate': ('완료율', '完了率', 'Done', '完成率'),
 'rate_x': ('(안 함 제외)', '(対応なし除く)', '(excl. dropped)', '(不含不做)'),
 'turn_owner': ('담당자 차례', '担当者の番', "Owner's turn", '轮到负责人'),
 'turn_req': ('요청자 차례', '要望者の番', "Requester's turn", '轮到需求方'),
 'g_make': ('만들거나 고칠 것', '作る・直すもの', 'To build or fix', '待实现或修改'),
 'g_rel': ('정식 반영할 것 (시험판에는 있다)', '正式反映するもの(試験版にはある)', 'To release (already in trial)', '待正式上线(试用版已有)'),
 'g_contact': ('연락해야 넘어가는 것', '連絡しないと進まないもの', 'Needs a message to move on', '需要联系才能推进'),
 'g_tell': ('끝났지만 아직 안 알린 것', '完了したが未連絡のもの', 'Finished, not yet told', '已完成但尚未通知'),
 'g_ans': ('답을 기다린다', '回答待ち', 'Waiting for an answer', '等待答复'),
 'g_val': ('구현은 끝났고 값을 기다린다', '実装済みで値を待つ', 'Built, waiting for values', '已实现，等待数据'),
 'recent': ('최근에 끝낸 것', '最近完了したもの', 'Recently finished', '最近完成'),
 'tabs': ('시트 안내', 'シート説明', 'Sheets', '工作表说明'),
 'tab1': ('완료 · 진행 중 · 시작 전: 단계별 목록이다. 요청 대장을 고쳐 다시 만들면 함께 갱신된다.', '完了・進行中・未着手: 段階別の一覧。要望台帳を直して作り直すと一緒に更新される。', 'Done, In progress, Not started: lists by stage. They update when the file is rebuilt from the request log.', '已完成、进行中、未开始: 按阶段的清单。修改需求台账并重新生成后一起更新。'),
 'tab2': ('요청 대장 · 적용 내역 · 배포 이력 · 문의·회신: 번호, 변경, 버전 같은 상세 기록이다.', '台帳・適用履歴・リリース履歴・問合せ: 番号や変更、版などの詳細記録。', 'The log, changes, releases and questions hold the details.', '台账、实施记录、发布记录、询问为详细记录。'),
 # 목록 칸
 'c_id': ('번호', '番号', 'No.', '编号'),
 'c_done_at': ('끝난 날', '完了日', 'Finished', '完成日'),
 'c_what': ('무엇을', '内容', 'Request', '内容'),
 'c_how': ('어떻게 처리했나', '対応内容', 'What was done', '处理内容'),
 'c_where': ('반영된 곳', '反映先', 'Applied to', '实施范围'),
 'c_after': ('남은 후속', '残りの対応', 'Follow-up', '后续'),
 'c_sofar': ('지금까지 한 것', 'これまでの対応', 'Done so far', '目前进展'),
 'c_next': ('다음에 할 일', '次の対応', 'Next step', '下一步'),
 'c_req_at': ('요청일', '要望日', 'Requested', '提出日'),
 'c_age': ('지난 날', '経過', 'Age', '已过'),
 'c_why': ('사유', '理由', 'Reason', '原因'),
 'days': ('일', '日', 'd', '天'),
 'done_sub': ('최근 것이 위다.', '新しいものが上。', 'Newest first.', '最新的在上。'),
 'wip_sub': ('누가 움직일 차례인지로 묶었다. 위쪽이 담당자 차례다.', '誰の番かでまとめた。上が担当者の番。', "Grouped by whose turn it is, owner first.", '按轮到谁分组，负责人在前。'),
 'rest_sub': ('손대지 않은 요청과 만들지 않기로 한 요청이다.', '未着手の要望と、対応しないと決めた要望。', 'Requests not started or dropped.', '未开始和决定不做的需求。'),
 # 요청 대장 묶음
 'gr_id': ('식별', '識別', 'ID', '标识'),
 'gr_req': ('요청', '要望', 'Request', '需求'),
 'gr_now': ('현재 상태', '現在の状態', 'Current state', '当前状态'),
 'gr_app': ('적용', '適用', 'Applied', '实施'),
 'gr_rel': ('배포', 'リリース', 'Release', '发布'),
 'gr_src': ('근거', '根拠', 'Source', '依据'),
 # 요청 대장 칸
 'orig': ('원래 번호', '元の番号', 'Original no.', '原编号'),
 'stage': ('단계', '段階', 'Stage', '阶段'),
 'type': ('유형', '種類', 'Type', '类型'),
 'area': ('분류', '分類', 'Area', '分类'),
 'when': ('요청 일시', '要望日時', 'Requested at', '提出时间'),
 'basis': ('일시 근거', '日時の根拠', 'Time basis', '时间依据'),
 'who': ('요청자', '要望者', 'From', '提出人'),
 'route': ('경로', '経路', 'Channel', '渠道'),
 'content': ('요청 내용', '要望内容', 'Request', '需求内容'),
 'quote': ('원문 발췌', '原文抜粋', 'Quote', '原文摘录'),
 'status': ('상태', '状態', 'Status', '状态'),
 'now': ('현황', '現況', 'Current state', '现状'),
 'done': ('처리 내용', '対応内容', 'What was done', '处理内容'),
 'next': ('다음 행동', '次の行動', 'Next step', '下一步'),
 'turn': ('누구 차례', '誰の番', 'Whose turn', '轮到谁'),
 'first': ('최초 적용일', '初回適用日', 'First applied', '首次实施'),
 'last': ('최종 적용일', '最終適用日', 'Last applied', '最后实施'),
 'targets': ('대상', '対象', 'Target', '对象'),
 'decision': ('결정번호', '決定番号', 'Decision', '决定编号'),
 'schema': ('스키마 변경', 'スキーマ変更', 'Schema change', '结构变更'),
 'ids': ('관리번호', '管理番号', 'Record IDs', '管理编号'),
 'rep': ('대표 변경', '代表変更', 'Main change', '主要变更'),
 'n_ref': ('변경 수', '変更数', 'Changes', '变更数'),
 'first_ver': ('처음 들어간 버전', '初回の版', 'First version', '首个版本'),
 'official': ('정식판 포함', '正式版に含む', 'In official', '含正式版'),
 'source': ('출처', '出典', 'Source', '出处'),
 'req_sub': ('요청 한 건에 한 줄. 단계·상태·유형·누구 차례를 필터로 고른다.', '要望1件1行。段階・状態・種類・誰の番でフィルターできる。', 'One row per request. Filter by stage, status, type or turn.', '每条需求一行，可按阶段、状态、类型、轮到谁筛选。'),
 # 적용 내역
 'a_title_sub': ('요청 하나에 적용이 여러 번이면 줄도 여러 개다.', '1つの要望に複数の適用があれば行も複数。', 'A request with several changes has several rows.', '一条需求多次实施则有多行。'),
 'a_req': ('요청번호', '要望番号', 'Request no.', '需求编号'),
 'a_ref': ('변경 번호', '変更番号', 'Change', '变更编号'),
 'a_when': ('적용 일시', '適用日時', 'Applied at', '实施时间'),
 'a_kind': ('구분', '区分', 'Kind', '类别'),
 'a_summary': ('내용', '内容', 'Summary', '内容'),
 'a_areas': ('바뀐 영역', '変更範囲', 'Areas', '变更范围'),
 'a_version': ('처음 들어간 버전', '初回の版', 'First version', '首个版本'),
 'a_official': ('정식판 포함', '正式版に含む', 'In official', '含正式版'),
 'manual': ('직접 작업', '手作業', 'Manual', '手工操作'),
 'feature': ('기능', '機能', 'Feature', '功能'),
 'fix': ('수정', '修正', 'Fix', '修复'),
 'dataop': ('데이터', 'データ', 'Data', '数据'),
 'doc': ('문서', '文書', 'Doc', '文档'),
 'release': ('버전', '版', 'Version', '版本'),
 'account': ('계정', 'アカウント', 'Account', '账号'),
 'yes': ('예', 'はい', 'Yes', '是'),
 'noo': ('아니오', 'いいえ', 'No', '否'),
 # 배포 이력
 'r_sub': ('버전별 기록이다. 강조한 줄이 지금 정식판이다.', '版ごとの記録。強調行が現在の正式版。', 'Per version. The highlighted row is the current official one.', '按版本记录，高亮行为当前正式版。'),
 'r_ver': ('버전', '版', 'Version', '版本'),
 'r_code': ('번호', '番号', 'Code', '编号'),
 'r_ref': ('만든 변경', '作成元の変更', 'Change', '来源变更'),
 'r_when': ('만든 일시', '作成日時', 'Built at', '构建时间'),
 'r_tag': ('태그', 'タグ', 'Tag', '标签'),
 'r_note': ('비고', '備考', 'Note', '备注'),
 'r_reqs': ('이 판에 처음 들어간 요청', 'この版に初めて入った要望', 'Requests first included', '首次包含的需求'),
 # 문의
 'q_sub': ('담당자가 보낸 질문 묶음과 받은 답이다.', '担当者が送った質問と受けた回答。', 'Questions sent by the owner and answers received.', '负责人发出的询问和收到的答复。'),
 'q_round': ('차수', '回', 'Round', '轮次'),
 'q_sent': ('보낸 일시', '送信日時', 'Sent at', '发送时间'),
 'q_dir': ('방향', '方向', 'Direction', '方向'),
 'q_route': ('경로', '経路', 'Channel', '渠道'),
 'q_body': ('내용', '内容', 'Content', '内容'),
 'q_n': ('문항 수', '質問数', 'Items', '问题数'),
 'q_reply': ('회신 일시', '回答日時', 'Answered at', '答复时间'),
 'q_sum': ('회신 요약', '回答要約', 'Answer', '答复摘要'),
 'q_state': ('상태', '状態', 'State', '状态'),
 'q_src': ('근거', '根拠', 'Source', '依据'),
 # 안내
 'g_status': ('상태 값', '状態の値', 'Status values', '状态值'),
 'g_stage': ('단계', '段階', 'Stages', '阶段'),
 'g_stage_done': ('상태가 정식 반영 또는 운영 반영', '状態が正式反映または運用反映', 'Status is live or in operation', '状态为正式上线或运营已上线'),
 'g_stage_wip': ('상태가 시험 반영, 자료 대기, 답변 대기, 구현 필요, 확인 필요', '状態が試験反映、資料待ち、回答待ち、実装必要、確認必要', 'Status is trial, waiting, to build or to verify', '状态为试用、等待、待实现或待确认'),
 'g_stage_todo': ('상태가 미착수', '状態が未着手', 'Status is not started', '状态为未开始'),
 'g_stage_no': ('상태가 하지 않음', '状態が対応しない', 'Status is dropped', '状态为不做'),
 'g_method': ('정한 방법', '決め方', 'How values were set', '判定方法'),
 'g_scope': ('자료 범위', '資料の範囲', 'Sources', '资料范围'),
 'g_diff': ('자료끼리 다른 곳', '資料間の相違', 'Conflicts between sources', '资料差异'),
}
def labels(lang, roles=None):
    """roles = {'owner': '개발자', 'requester': 'EE 담당자'} 처럼 주면 두 역할 이름을 모든 문구에서 바꾼다.
    프로젝트마다 「누가 담당자인가」가 헷갈릴 때 쓴다(2026-12-30 Web_Example)."""
    i = LANGS.index(lang)
    T = {k: v[i] for k, v in _T.items()}
    if not roles: return T
    ow, rq = T['owner'], T['requester']
    def sub(v):
        # 바꾼 이름이 다른 쪽 낱말을 품을 수 있어(EE 담당자) 자리표를 거친다
        return v.replace(rq, '\x00R').replace(ow, '\x00O').replace('\x00O', roles.get('owner', ow)).replace('\x00R', roles.get('requester', rq))
    return {k: sub(v) for k, v in T.items()}
def read_roles(lang, owner_head, req_head):
    """한눈에 시트의 두 차례 머리글(수식 글자)에서 역할 이름을 되읽는다. 기본값이면 None."""
    T = labels(lang); out = {}
    for key, tkey, head in (('owner', 'turn_owner', owner_head), ('requester', 'turn_req', req_head)):
        m = re.match(r'^="(.*?)  "&', str(head or ''))
        if not m: continue
        pre, post = T[tkey].split(T[key])
        txt = m.group(1)
        if txt.startswith(pre) and txt.endswith(post):
            name = txt[len(pre):len(txt) - len(post)] if post else txt[len(pre):]
            if name and name != T[key]: out[key] = name
    return out or None
def count_fmt(lang, n):
    return {'Kor': f'{n}건', 'Jpn': f'{n}件', 'Eng': f'{n}', 'Chn': f'{n}项'}[lang]
def count_suffix(lang):
    return {'Kor': '건', 'Jpn': '件', 'Eng': '', 'Chn': '项'}[lang]
def month_fmt(lang, y, m, n):
    return {'Kor': f'{y}년 {m}월  {n}건', 'Jpn': f'{y}年{m}月  {n}件', 'Eng': f'{y}-{m:02d}  ({n})', 'Chn': f'{y}年{m}月  {n}项'}[lang]
