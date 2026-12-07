"""古籍单卷对读 Flask 应用。"""
import os

from flask import (Flask, abort, jsonify, redirect, render_template,
                   request, url_for)

from . import db as dbmod
from .lcs import (MAX_LEN, PinError, analyze, baseline_solution,
                  doubt_solutions, validate_pins)

DB_PATH = os.environ.get('DUIREAD_DB', '/data/duidui.db')


def create_app(db_path=None):
    app = Flask(__name__)
    path = db_path or DB_PATH
    dbmod.init_db(path)

    def conn():
        return dbmod.get_db(path)

    @app.route('/')
    def index():
        with conn() as c:
            volumes = dbmod.list_volumes(c)
        return render_template('index.html', volumes=volumes,
                               max_len=MAX_LEN)

    @app.route('/volumes', methods=['POST'])
    def create_volume():
        title = (request.form.get('title') or '').strip() or '未命名卷'
        left = _clean_text(request.form.get('left_text', ''))
        right = _clean_text(request.form.get('right_text', ''))
        if not left or not right:
            return render_template('index.html',
                                   volumes=dbmod.list_volumes(conn()),
                                   max_len=MAX_LEN,
                                   error='两份录文都不能为空（仅含空白也不行）'), 400
        if len(left) > MAX_LEN or len(right) > MAX_LEN:
            return render_template('index.html',
                                   volumes=dbmod.list_volumes(conn()),
                                   max_len=MAX_LEN,
                                   error=f'每份录文至多 {MAX_LEN} 字'), 400
        with conn() as c:
            vid = dbmod.create_volume(c, title[:80], left, right)
        return redirect(url_for('reader', volume_id=vid))

    @app.route('/volumes/<int:volume_id>')
    def reader(volume_id):
        with conn() as c:
            vol = dbmod.get_volume(c, volume_id)
            if vol is None:
                abort(404)
            pins = dbmod.get_pins(c, volume_id)
        payload = _build_payload(vol, pins)
        return render_template('reader.html', vol=vol, payload=payload,
                               max_len=MAX_LEN)

    @app.route('/api/volumes/<int:volume_id>/analyze')
    def api_analyze(volume_id):
        with conn() as c:
            vol = dbmod.get_volume(c, volume_id)
            if vol is None:
                abort(404)
            pins = dbmod.get_pins(c, volume_id)
        return jsonify(_build_payload(vol, pins))

    @app.route('/api/volumes/<int:volume_id>/pins', methods=['POST'])
    def api_add_pin(volume_id):
        data = request.get_json(silent=True) or {}
        try:
            li = int(data['left_idx'])
            ri = int(data['right_idx'])
        except (KeyError, TypeError, ValueError):
            return jsonify({'ok': False, 'reason': '参数需要整数 left_idx/right_idx'}), 400
        with conn() as c:
            vol = dbmod.get_volume(c, volume_id)
            if vol is None:
                abort(404)
            ok, result = dbmod.add_pin(c, volume_id, li, ri)
            if not ok:
                # 保留当前结果：返回现有分析，不改动任何钉定
                pins = dbmod.get_pins(c, volume_id)
                return jsonify({'ok': False, 'reason': result,
                                'analysis': _build_payload(vol, pins)}), 409
            pins = dbmod.get_pins(c, volume_id)
        return jsonify({'ok': True, 'analysis': _build_payload(vol, pins)})

    @app.route('/api/volumes/<int:volume_id>/pins/<int:left_idx>/<int:right_idx>',
               methods=['DELETE'])
    def api_delete_pin(volume_id, left_idx, right_idx):
        with conn() as c:
            vol = dbmod.get_volume(c, volume_id)
            if vol is None:
                abort(404)
            dbmod.delete_pin(c, volume_id, left_idx, right_idx)
            pins = dbmod.get_pins(c, volume_id)
        return jsonify({'ok': True, 'analysis': _build_payload(vol, pins)})

    @app.route('/api/volumes/<int:volume_id>/doubt')
    def api_doubt(volume_id):
        side = request.args.get('side', '')
        try:
            index = int(request.args.get('index', ''))
        except ValueError:
            return jsonify({'ok': False, 'reason': 'index 需为整数'}), 400
        if side not in ('L', 'R'):
            return jsonify({'ok': False, 'reason': "side 只接受 'L' 或 'R'"}), 400
        with conn() as c:
            vol = dbmod.get_volume(c, volume_id)
            if vol is None:
                abort(404)
            pins = dbmod.get_pins(c, volume_id)
        a, b = vol['left_text'], vol['right_text']
        text = a if side == 'L' else b
        if not (0 <= index < len(text)):
            return jsonify({'ok': False, 'reason': '字位超出录文范围'}), 400
        out = doubt_solutions(a, b, pins, side, index)
        if out is None:
            return jsonify({'ok': False,
                            'reason': '该字不在疑字集合中（可能是确定字或落空字）'}), 404
        return jsonify({'ok': True, **_serialize_doubt(out)})

    return app


def _clean_text(raw):
    # 去掉所有空白字符；录文按要求为无标点文本，标点由录入端自行排除
    return ''.join(raw.split())


def _build_payload(vol, pins):
    a, b = vol['left_text'], vol['right_text']
    try:
        pins = validate_pins(a, b, pins)
    except PinError as exc:
        # 数据库内钉定理论上始终合法；防御性处理
        pins, pin_error = [], str(exc)
    else:
        pin_error = None
    res = analyze(a, b, pins)
    baseline = baseline_solution(a, b, pins)
    pair_map_l = {i: j for i, j in baseline}
    pair_map_r = {j: i for i, j in baseline}
    certain = sorted(res['certain'])
    candidates = sorted(res['candidates'])
    pin_set = set(pins)
    return {
        'volume_id': vol['id'],
        'title': vol['title'],
        'left_text': a,
        'right_text': b,
        'stats': {
            'left_len': len(a),
            'right_len': len(b),
            'total_pairs': res['total'],
            'certain_count': len(res['certain']),
            'candidate_count': len(res['candidates']),
            'pin_count': len(pins),
        },
        'pins': [{'left_idx': i, 'right_idx': j} for i, j in pins],
        'certain': [{'left_idx': i, 'right_idx': j,
                     'pinned': (i, j) in pin_set} for i, j in certain],
        'candidates': [{'left_idx': i, 'right_idx': j,
                        'pinned': (i, j) in pin_set} for i, j in candidates],
        'baseline': {'pair_by_left': pair_map_l, 'pair_by_right': pair_map_r},
        'row_candidates': {str(i): v for i, v in
                           res['row_candidates'].items()},
        'col_candidates': {str(j): v for j, v in
                           res['col_candidates'].items()},
        'pin_error': pin_error,
    }


def _serialize_doubt(out):
    return {
        'char': out['char'],
        'total': out['total'],
        'options': [
            {'note': opt['note'],
             'focus': (list(opt['focus']) if opt['focus'] else None),
             'pairs': [[i, j] for i, j in opt['pairs']]}
            for opt in out['options']
        ],
    }
