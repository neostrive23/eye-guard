"""Pure timing model. No Windows APIs; safe to test without locking a screen."""
from dataclasses import dataclass, asdict


@dataclass
class Settings:
    reminder_minutes: int = 20
    lock_minutes: int = 60
    rest_minutes: int = 10
    warning_seconds: int = 60
    idle_seconds: int = 120

    def validate(self):
        limits = {'reminder_minutes': (1, 120), 'lock_minutes': (5, 240),
                  'rest_minutes': (1, 60), 'warning_seconds': (10, 120),
                  'idle_seconds': (30, 600)}
        for key, (low, high) in limits.items():
            value = getattr(self, key)
            if type(value) is not int or not low <= value <= high:
                raise ValueError(f'{key} 应在 {low}—{high} 之间')
        return self


class Engine:
    def __init__(self, settings, cycle=0):
        self.settings = settings
        self.cycle = max(0, float(cycle))
        self.micro = self.cycle % (settings.reminder_minutes * 60)
        self.away = 0.0
        self.natural_recorded = False
        self.pending = None
        self.pause_until = 0
        self.reading_mode = False

    def cancel(self, reason):
        if not self.pending:
            return []
        result = [{'type': 'break_finished', 'id': self.pending['id'],
                   'outcome': reason, 'rest_seconds': self.pending.get('rest', 0)}]
        self.pending = None
        self.cycle = self.micro = 0
        return result

    def step(self, dt, now, idle, interactive, plan_id):
        """dt is observed wall time; long gaps are never counted as usage/rest."""
        events = []
        if dt > 5 or dt < 0:
            # Suspend/resume or stalled process: cannot verify the missing time.
            self.away = 0
            if self.pending and self.pending['phase'] in ('rest', 'locking'):
                events += self.cancel('unverified_gap')
            events.append({'type': 'observation_gap', 'seconds': max(0, dt)})
            return 0, events
        paused = now < self.pause_until
        active = interactive and (self.reading_mode or idle < min(self.settings.idle_seconds, self.settings.rest_minutes * 60))
        usage = dt if active and not paused else 0
        # Inactivity is only a proxy for a break; never claim that eyes rested.
        if not interactive:
            self.away += dt
        elif not self.reading_mode:
            self.away = max(0, idle)
        else:
            self.away = 0
        if self.away < self.settings.rest_minutes * 60:
            self.natural_recorded = False
        p = self.pending
        if p:
            if p['phase'] == 'warning':
                if not interactive:
                    p['phase'] = 'rest'
                    p['rest'] = dt
                    events.append({'type': 'lock_observed', 'id': p['id'], 'source': 'manual_or_system'})
                elif now >= p['deadline'] and not paused:
                    p['phase'] = 'locking'
                    p['deadline'] = now + 10
                    events.append({'type': 'request_lock', 'id': p['id']})
            elif p['phase'] == 'locking':
                if not interactive:
                    p['phase'] = 'rest'
                    p['rest'] = dt
                    events.append({'type': 'lock_observed', 'id': p['id'], 'source': 'after_request'})
                elif now >= p['deadline']:
                    events += self.cancel('lock_failed')
            elif p['phase'] == 'rest':
                if not interactive:
                    p['rest'] += dt
                elif p['rest'] < self.settings.rest_minutes * 60:
                    events += self.cancel('early_unlock')
                if self.pending and p['rest'] >= self.settings.rest_minutes * 60:
                    events += self.cancel('completed')
                    self.natural_recorded = True
            return usage, events
        if self.away >= self.settings.rest_minutes * 60:
            self.cycle = self.micro = 0
            if not self.natural_recorded:
                events.append({'type': 'natural_rest', 'basis': 'locked' if not interactive else 'input_idle'})
                self.natural_recorded = True
        if paused:
            return 0, events
        self.cycle += usage
        self.micro += usage
        if self.cycle >= self.settings.lock_minutes * 60:
            self.pending = {'id': plan_id, 'phase': 'warning', 'deadline': now + self.settings.warning_seconds, 'rest': 0}
            events.append({'type': 'break_due', 'id': plan_id, 'target_seconds': self.settings.rest_minutes * 60,
                           'warning_seconds': self.settings.warning_seconds})
            self.cycle = self.micro = 0
        elif self.micro >= self.settings.reminder_minutes * 60:
            self.micro = 0
            events.append({'type': 'look_far'})
        return usage, events

    def snapshot(self):
        return {'cycle': self.cycle, 'settings': asdict(self.settings)}
