"""Local reminder schedules, durable delivery queue and original reminder phrases."""
from datetime import datetime, timedelta, timezone
import json
import random
import uuid

TZ = timezone(timedelta(hours=8))
KINDS = {'once': '指定日期一次', 'daily': '每天', 'weekdays': '周一至周五', 'interval': '每隔若干分钟'}
PHRASES = [
    '松开肩膀，舒展背脊，把注意力放回身体。',
    '脚踏实地站一会儿，让身体换个姿势。',
    '认真感受一次呼吸，也听听身体的声音。',
    '别等身体抗议，才想起温柔地照顾它。',
    '今天的一次按时休息，是给明天的自己留余地。',
    '把睡眠和吃饭，也放进今天的重要事项里。',
    '愿你追逐远方，也照顾好此刻的自己。',
    '停一停，身体也值得被认真对待。',
    '起身走几步，让思绪跟着脚步舒展开。',
    '放松肩颈，把目光慢慢放远些。',
    '给双脚一点时间，去走一段没有任务的路。',
    '今日不必走很远，先从离开座位开始。',
    '想去的地方很远，记得照顾赶路的人。',
    '理想值得奔赴，沿途的风景也值得停留。',
    '把日子过得扎实，让愿望慢慢长出根。',
    '你想成为的人，也需要一个健康的今天。',
    '孩子的成长不会暂停，留一点目光给身边的人。',
    '陪伴有时很简单：放下手里的事，认真听一会儿。',
    '今天，和孩子一起看一看天空是什么颜色。',
    '留一点从容，给一次拥抱、一段散步和一个故事。',
    '行到水穷处，坐看云起时。——王维',
    '采菊东篱下，悠然见南山。——陶渊明',
    '人闲桂花落，夜静春山空。——王维',
    '人间有味是清欢。——苏轼',
    '重要的事，不一定都在催你。',
    '为日子留一点空白，才能看见真正重要的东西。',
    '有时停下来，才能分清忙碌和方向。',
    '不必把每一分钟填满，留白也是生活的一部分。',
    '把问题暂时放下，换一个角度再回来。',
    '给思考一点安静，让答案慢慢浮现。',
    '先看看真实的世界，再回到心里的问题。',
    '今天有什么值得珍惜，值得你停留片刻？',
]


def custom_reminder_text(delivery, choose_phrase):
    """Explicit user content is the only message; fallback is chosen lazily."""
    message = str(delivery.get('message') or '').strip()
    return message if message else choose_phrase()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def normalize_task(fields, now):
    kind = fields.get('kind', 'daily')
    if kind not in KINDS:
        raise ValueError('请选择支持的重复方式')
    title = str(fields.get('title', '')).strip()
    message = str(fields.get('message', '')).strip()
    if not title or len(title) > 60:
        raise ValueError('提醒名称须为1—60个字符')
    if len(message) > 300:
        raise ValueError('提醒正文最多300个字符')
    result = {'title': title, 'message': message, 'kind': kind, 'enabled': bool(fields.get('enabled', True))}
    if kind == 'interval':
        try:
            minutes = int(fields.get('interval_minutes', 60))
        except (ValueError, TypeError):
            raise ValueError('间隔分钟数必须是整数')
        if not 1 <= minutes <= 10080:
            raise ValueError('间隔须为1—10080分钟')
        result['interval_minutes'] = minutes
    else:
        try:
            clock = datetime.strptime(str(fields.get('time', '')), '%H:%M').strftime('%H:%M')
        except ValueError:
            raise ValueError('时间请填写为 HH:MM，例如 21:30')
        result['time'] = clock
        if kind == 'once':
            try:
                date = datetime.strptime(str(fields.get('date', '')), '%Y-%m-%d').date()
            except ValueError:
                raise ValueError('日期请填写为 YYYY-MM-DD')
            result['date'] = date.isoformat()
            moment = datetime.fromisoformat(result['date'] + 'T' + clock).replace(tzinfo=TZ)
            if result['enabled'] and moment <= now:
                raise ValueError('一次性提醒时间需要晚于现在')
    return result


def next_due(task, after):
    after = after.astimezone(TZ)
    if task['kind'] == 'interval':
        return after + timedelta(minutes=task['interval_minutes'])
    hour, minute = map(int, task['time'].split(':'))
    if task['kind'] == 'once':
        return datetime.fromisoformat(task['date']).replace(hour=hour, minute=minute, tzinfo=TZ)
    candidate = after.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= after:
        candidate += timedelta(days=1)
    while task['kind'] == 'weekdays' and candidate.weekday() >= 5:
        candidate += timedelta(days=1)
    return candidate


class ReminderStore:
    def __init__(self, path):
        self.path = path
        if path.exists():
            self.data = json.loads(path.read_text(encoding='utf-8'))
            if self.data.get('version') != 1 or not isinstance(self.data.get('tasks'), list):
                raise ValueError('reminder_config.json 格式无效')
        else:
            self.data = {'version': 1, 'phrases': PHRASES.copy(), 'tasks': [], 'pending': []}
            self.save()
        self.data.setdefault('pending', [])
        self.last_phrase = None

    @property
    def tasks(self):
        return self.data['tasks']

    def save(self):
        write_json(self.path, self.data)

    def phrase(self):
        lines = self.data.get('phrases') or PHRASES
        choices = [line for line in lines if line != self.last_phrase] or lines
        self.last_phrase = random.choice(choices)
        return self.last_phrase

    def set_phrases(self, lines):
        values = list(dict.fromkeys(line.strip() for line in lines if line.strip()))
        if not values or len(values) > 100 or any(len(line) > 120 for line in values):
            raise ValueError('请填写1—100句，每行一句，每句不超过120个字符')
        self.data['phrases'] = values
        self.save()

    def upsert(self, fields, now, task_id=None):
        task = normalize_task(fields, now)
        previous = next((t for t in self.tasks if t['id'] == task_id), None)
        task.update(id=task_id or uuid.uuid4().hex, next_at=next_due(task, now).isoformat(),
                    last_status='尚未触发', created_at=previous['created_at'] if previous else now.isoformat())
        if task_id and not previous:
            raise ValueError('所选提醒已不存在')
        if previous:
            schedule_keys = ('kind', 'enabled', 'time', 'date', 'interval_minutes')
            same_schedule = all(task.get(key) == previous.get(key) for key in schedule_keys)
            if same_schedule:
                for key in ('next_at', 'last_status', 'last_triggered_at'):
                    if key in previous:
                        task[key] = previous[key]
            self.tasks[self.tasks.index(previous)] = task
            if same_schedule:
                for pending in self.data['pending']:
                    if pending['task_id'] == task_id:
                        pending.update(title=task['title'], message=task['message'])
            else:
                self.data['pending'] = [p for p in self.data['pending'] if p['task_id'] != task_id]
        else:
            self.tasks.append(task)
        self.save()
        return task

    def remove(self, task_id):
        self.data['tasks'] = [t for t in self.tasks if t['id'] != task_id]
        self.data['pending'] = [p for p in self.data['pending'] if p['task_id'] != task_id]
        self.save()

    def toggle(self, task_id, now):
        task = next(t for t in self.tasks if t['id'] == task_id)
        if not task['enabled']:
            if task['kind'] == 'once' and next_due(task, now) <= now:
                raise ValueError('此一次性提醒已过期，请先修改日期或时间')
            task['next_at'] = next_due(task, now).isoformat()
        task['enabled'] = not task['enabled']
        if not task['enabled']:
            self.data['pending'] = [p for p in self.data['pending'] if p['task_id'] != task_id]
        self.save()

    def poll(self, now):
        events, changed = [], False
        for task in self.tasks:
            if not task['enabled']:
                continue
            due = datetime.fromisoformat(task['next_at'])
            if now < due:
                continue
            age = (now - due).total_seconds()
            outcome = 'queued' if age <= 300 else 'missed'
            task['last_status'] = '等待显示' if outcome == 'queued' else '错过：超过5分钟'
            task['last_triggered_at'] = due.isoformat()
            if outcome == 'queued':
                self.data['pending'].append({'id': uuid.uuid4().hex, 'task_id': task['id'],
                                             'title': task['title'], 'message': task['message'],
                                             'due_at': due.isoformat()})
            events.append({'type': 'custom_reminder_due', 'task_id': task['id'], 'title': task['title'],
                           'due_at': due.isoformat(), 'outcome': outcome})
            if task['kind'] == 'once':
                task['enabled'] = False
            elif task['kind'] == 'interval':
                period = task['interval_minutes'] * 60
                steps = int(age // period) + 1
                task['next_at'] = (due + timedelta(seconds=steps * period)).isoformat()
            else:
                task['next_at'] = next_due(task, now).isoformat()
            changed = True
        for pending in self.data['pending'][:]:
            if (now - datetime.fromisoformat(pending['due_at'])).total_seconds() > 300:
                self.data['pending'].remove(pending)
                task = next((t for t in self.tasks if t['id'] == pending['task_id']), None)
                if task:
                    task['last_status'] = '错过：排队超过5分钟'
                events.append({'type': 'custom_reminder_expired', 'task_id': pending['task_id'], 'id': pending['id']})
                changed = True
        if changed:
            self.save()
        return events

    def peek(self):
        return self.data['pending'][0] if self.data['pending'] else None

    def finish(self, pending_id, outcome):
        pending = next((p for p in self.data['pending'] if p['id'] == pending_id), None)
        if not pending:
            return
        self.data['pending'].remove(pending)
        task = next((t for t in self.tasks if t['id'] == pending['task_id']), None)
        if task:
            task['last_status'] = {'acknowledged': '已确认', 'dismissed': '已关闭', 'interrupted': '显示被中断',
                                   'elapsed': '已展示20秒', 'app_exit': '退出时中断'}.get(outcome, outcome)
        self.save()
