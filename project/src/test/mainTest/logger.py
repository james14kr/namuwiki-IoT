import threading
from datetime import datetime

_print_lock = threading.Lock()

ICONS = {
    'temp'   : '🌡',
    'ldr'    : '☀',
    'soil'   : '🌱',
    'db'     : '💾',
    'fan'    : '🌀',
    'led'    : '💡',
    'pump'   : '💧',
    'error'  : '⚠',
    'system' : '⚙',
}

def _now():
    return datetime.now().strftime('%H:%M:%S')

def _status(flag):
    return 'ON ' if flag else 'OFF'

def log_sensor(kind, **kwargs):
    """
    센서값 + 액추에이터 상태 + 저장 이유를 한 줄로 출력
    kind: 'temp' | 'ldr' | 'soil'
    """
    icon = ICONS.get(kind, '•')
    ts   = _now()

    if kind == 'temp':
        temp_c   = kwargs.get('temp_c')
        humidity = kwargs.get('humidity')
        fan      = kwargs.get('fan')
        reason   = kwargs.get('reason', '')
        line = (
            f"[{ts}] {icon} 온습도  "
            f"온도 {temp_c:5.1f}°C  습도 {humidity:5.1f}%  "
            f"| {ICONS['fan']} 팬 {_status(fan)}"
        )
        if reason:
            line += f"  ({reason})"

    elif kind == 'ldr':
        lux    = kwargs.get('lux')
        led    = kwargs.get('led')
        reason = kwargs.get('reason', '')
        line = (
            f"[{ts}] {icon} 조도    "
            f"조도 {lux:8.1f} lux  "
            f"| {ICONS['led']} LED {_status(led)}"
        )
        if reason:
            line += f"  ({reason})"

    elif kind == 'soil':
        soil   = kwargs.get('soil')
        pump   = kwargs.get('pump')
        reason = kwargs.get('reason', '')
        line = (
            f"[{ts}] {icon} 토양    "
            f"수분 {soil:5.1f}%       "
            f"| {ICONS['pump']} 펌프 {_status(pump)}"
        )
        if reason:
            line += f"  ({reason})"

    else:
        line = f"[{ts}] {icon} {kwargs}"

    with _print_lock:
        print(line)

def log_db(success, **kwargs):
    """DB 저장 결과 출력"""
    ts = _now()
    if success:
        t  = kwargs.get('temp_c', '-')
        h  = kwargs.get('humidity', '-')
        l  = kwargs.get('lux', '-')
        s  = kwargs.get('soil', '-')
        fa = _status(kwargs.get('fan', 0))
        le = _status(kwargs.get('led', 0))
        pu = _status(kwargs.get('pump', 0))
        line = (
            f"[{ts}] {ICONS['db']} DB저장  "
            f"온도 {t}°C  습도 {h}%  조도 {l}lux  수분 {s}%  "
            f"| 🌀팬 {fa} 💡LED {le} 💧펌프 {pu}"
            f" "
        )
    else:
        reason = kwargs.get('reason', '알 수 없는 오류')
        line = f"[{ts}] {ICONS['db']} DB저장  실패 → {reason}"

    with _print_lock:
        print(line)

def log_system(msg):
    """시스템/스레드 시작·종료 메시지"""
    with _print_lock:
        print(f"[{_now()}] {ICONS['system']} {msg}")

def log_error(kind, msg):
    """오류 메시지"""
    icon = ICONS.get(kind, ICONS['error'])
    with _print_lock:
        print(f"[{_now()}] {ICONS['error']} {icon} 오류  {msg}")