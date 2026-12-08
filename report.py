"""Local JSONL audit log -> standalone HTML review; no remote scripts."""
import json
import html
from collections import defaultdict
from pathlib import Path

OUTCOMES = {'completed': '锁屏休息达标', 'early_unlock': '提前解锁', 'skipped': '主动跳过',
            'paused': '暂停中断', 'stopped': '退出中断', 'restart': '程序重启中断',
            'lock_failed': '锁屏未确认', 'unverified_gap': '睡眠/观测中断'}


def read_events(path):
    rows = []
    if path.exists():
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                rows.append(json.loads(line))
            except (ValueError, TypeError):
                continue
    return rows


def summarize(events):
    days = defaultdict(lambda: {'seconds': 0, 'night_seconds': 0, 'paused': 0, 'due': 0, 'completed': 0,
                                'natural': 0, 'look_far': 0, 'outcomes': defaultdict(int)})
    plans = {}
    for row in events:
        day = row['at'][:10]
        d = days[day]
        kind = row['type']
        if kind == 'usage':
            d['seconds'] += row.get('seconds', 0)
            if int(row['at'][11:13]) >= 23 or int(row['at'][11:13]) < 6:
                d['night_seconds'] += row.get('seconds', 0)
            d['paused'] += row.get('paused_seconds', 0)
        elif kind == 'break_due':
            if row['id'] not in plans:
                plans[row['id']] = {**row, 'day': day, 'outcome': 'pending', 'rest_seconds': 0}
                d['due'] += 1
        elif kind == 'break_finished' and row['id'] in plans:
            p = plans[row['id']]
            if p['outcome'] != 'pending':
                continue
            p.update(outcome=row['outcome'], rest_seconds=row.get('rest_seconds', 0))
            owner = days[p['day']]
            owner['outcomes'][row['outcome']] += 1
            if row['outcome'] == 'completed':
                owner['completed'] += 1
        elif kind == 'natural_rest':
            d['natural'] += 1
        elif kind == 'look_far':
            d['look_far'] += 1
    return dict(days), plans


def generate(base):
    base = Path(base)
    events = read_events(base / 'data' / 'events.jsonl')
    days, plans = summarize(events)
    daily_rows = []
    for day, d in sorted(days.items(), reverse=True):
        if not any((d['seconds'], d['due'], d['natural'], d['paused'])):
            continue
        rate = f"{d['completed'] / d['due']:.0%}" if d['due'] else '—'
        early = d['outcomes'].get('early_unlock', 0)
        skips = d['outcomes'].get('skipped', 0) + d['outcomes'].get('paused', 0)
        daily_rows.append(f"<tr><td>{day}</td><td>{d['seconds']/3600:.2f} 小时</td><td>{d['due']}</td>"
                          f"<td>{d['completed']}</td><td>{rate}</td><td>{early}</td><td>{skips}</td>"
                          f"<td>{d['natural']}</td><td>{d['paused']/60:.0f} 分钟</td><td>{d['night_seconds']/60:.0f} 分钟</td></tr>")
    details = []
    for p in sorted(plans.values(), key=lambda x: x['at'], reverse=True):
        outcome = OUTCOMES.get(p['outcome'], '待完成 / 正在预告')
        details.append(f"<tr><td>{html.escape(p['at'][:19].replace('T',' '))}</td><td>{p['target_seconds']/60:.0f} 分钟</td>"
                       f"<td>{p['rest_seconds']/60:.1f} 分钟</td><td>{outcome}</td></tr>")
    # All advice refers only to observed behavior, never to vision changes.
    recent = [d for day, d in sorted(days.items())[-7:]]
    total_due = sum(d['due'] for d in recent)
    total_ok = sum(d['completed'] for d in recent)
    early = sum(d['outcomes'].get('early_unlock', 0) for d in recent)
    advice = ['先积累至少一周记录，比较工作日和周末的用屏时长与休息执行率。']
    if early:
        advice.append(f'最近7个有记录的日期有 {early} 次提前解锁：可把休息安排在任务节点，锁屏后离开座位，避免随手解锁。')
    if any(d['paused'] >= 1800 for d in recent):
        advice.append('出现单日暂停达到30分钟的情况；暂停期间用屏不计入统计，复盘时需要一并考虑。')
    if sum(d['night_seconds'] for d in recent) >= 1800:
        advice.append('最近记录中有23:00—06:00的用屏累计超过30分钟，可尝试固定晚间结束时间，把AI学习移到更早时段。')
    rate = f'{total_ok / total_due:.0%}' if total_due else '暂无触发记录'
    markup = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>护眼执行复盘</title>
<style>body{font:16px/1.7 'Microsoft YaHei',sans-serif;background:#f2f6f4;color:#203d36;margin:0}main{max-width:1200px;margin:40px auto;padding:28px;background:white;border-radius:18px}h1{margin:0}h2{margin-top:32px}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:11px;border-bottom:1px solid #dbe6df}th{background:#edf5ef}.note{color:#596b63}.metric{font-size:32px;color:#157459}section{overflow-x:auto}li{margin:8px 0}</style><main>
<h1>护眼执行复盘</h1><p class="note">本地记录 · 手动刷新报告后查看最新数据 · 数据保存在程序的 data 文件夹</p>
'''
    markup += f'<p>最近7个有记录日期 · 设备休息执行率</p><div class="metric">{rate}</div>'
    markup += '<p class="note">执行率 = 达到目标锁屏时长的计划次数 ÷ 触发的休息计划次数。跳过、提前解锁、中断、锁屏失败和待完成均保留在分母中。跨日计划归于触发当天；自然离屏休息单列，不加入计划执行率。</p>'
    markup += '<h2>每天执行情况</h2><section><table><tr><th>日期</th><th>活跃用屏估计</th><th>应休息</th><th>达标</th><th>执行率</th><th>提前解锁</th><th>跳过/暂停中断</th><th>自然离屏达标</th><th>暂停时长</th><th>夜间用屏<br>23:00—06:00</th></tr>'
    markup += ''.join(daily_rows) or '<tr><td colspan="10">尚无记录。程序开始运行后自动积累。</td></tr>'
    markup += '</table></section><h2>每次休息明细</h2><section><table><tr><th>触发时间（北京时间）</th><th>目标</th><th>连续锁屏时长</th><th>结果</th></tr>'
    markup += ''.join(details) or '<tr><td colspan="4">尚未触发休息计划。</td></tr>'
    markup += '</table></section><h2>可以改善的方向</h2><ul>' + ''.join(f'<li>{html.escape(a)}</li>' for a in advice) + '</ul>'
    markup += '<p class="note">统计口径：键鼠活动估算本台电脑用屏；默认无操作2分钟后停止累计，阅读/视频模式例外。锁屏或安全桌面不可交互连续满目标时间才记计划达标；Windows安全提示也可能被识别为不可交互。自然离屏仅由无操作/锁屏推断。暂停、程序未运行、睡眠及观测缺口无法完整统计；不记录手机或其他设备，也不能证明实际远眺或眼睛得到休息。20秒远眺仅记录提醒发出，不计作已执行。此报告不评价视力或治疗效果。</p></main></html>'
    target = base / '复盘报告.html'
    target.write_text(markup, encoding='utf-8')
    return target
