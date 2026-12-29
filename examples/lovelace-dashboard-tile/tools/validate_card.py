"""Offline validator for standalone Toque Companion v0.4.0 dashboard cards and SVG assets."""
from pathlib import Path
import argparse
import json
import re
import subprocess
import xml.etree.ElementTree as ET
import yaml

PKG_ROOT = Path(__file__).resolve().parents[1]

EXPECTED_SUFFIXES = [
    'sensor.{p}status',
    'sensor.{p}temperature',
    'sensor.{p}target_temperature',
    'sensor.{p}weight',
    'sensor.{p}speed_level',
    'sensor.{p}time_remaining',
    'sensor.{p}estimated_end',
    'sensor.{p}program',
    'sensor.{p}current_recipe',
    'sensor.{p}step',
    'sensor.{p}current_step',
    'sensor.{p}waiting_recipe',
    'sensor.{p}last_activity',
    'sensor.{p}base_link',
    'sensor.{p}fault_message',
    'binary_sensor.{p}bowl_present',
    'binary_sensor.{p}fault',
    'binary_sensor.{p}heater',
    'binary_sensor.{p}hot_contents',
    'binary_sensor.{p}lid_open',
    'binary_sensor.{p}motor',
    'binary_sensor.{p}scale_stable',
    'binary_sensor.{p}preheating',
    'binary_sensor.{p}standby',
    'binary_sensor.{p}read_only_on_robot',
    'image.{p}recipe_photo',
    'button.{p}pause',
    'button.{p}stop',
    'button.{p}tare_scale',
    'event.{p}cooking',
]

OPTIONAL_FULL_BUTTONS = [
    'button.{p}resume',
    'button.{p}dismiss_ended_job',
    'button.{p}skip_preheat',
    'button.{p}stop_guided_recipe',
]


def walk(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk(v)


def _extract_style_prop(card_styles: list, prop: str) -> str:
    for item in card_styles:
        if isinstance(item, dict) and prop in item:
            return str(item[prop])
    raise AssertionError(f'Missing styles.card property {prop!r}')


def _has_read_only_guard(conditions: list, ro_entity: str) -> bool:
    for c in conditions or []:
        if (
            isinstance(c, dict)
            and c.get('condition') == 'state'
            and c.get('entity') == ro_entity
            and c.get('state_not') == 'on'
        ):
            return True
    return False


def validate_card(card_path: Path) -> dict:
    card = yaml.safe_load(card_path.read_text(encoding='utf8'))
    card_type = card.get('type')
    assert card_type in ('picture-elements', 'vertical-stack'), (
        f'{card_path}: expected picture-elements or vertical-stack, got {card_type}'
    )

    is_layout_b = card_type == 'vertical-stack'
    drawer_js = None
    if is_layout_b:
        stack_cards = card.get('cards') or []
        assert len(stack_cards) == 3, f'{card_path}: expected 3 cards in vertical-stack, found {len(stack_cards)}'
        frame_card, drawer_cond, actions_cond = stack_cards
        assert frame_card.get('type') == 'picture-elements', f'{card_path}: card 1 must be picture-elements'
        assert drawer_cond.get('type') == 'conditional', f'{card_path}: card 2 must be conditional'
        drawer_card = drawer_cond.get('card') or {}
        assert drawer_card.get('type') == 'custom:button-card'
        assert drawer_card.get('name') == 'Monsieur Cuisine Connect Recipe Hero Drawer'
        drawer_js = drawer_card['custom_fields']['hero'][3:-3]
        assert actions_cond.get('type') == 'conditional', f'{card_path}: card 3 must be conditional'
        actions_stack = actions_cond.get('card') or {}
        assert actions_stack.get('type') == 'horizontal-stack', f'{card_path}: card 3 must wrap horizontal-stack'
        action_cards = actions_stack.get('cards') or []
        assert len(action_cards) == 3, f'{card_path}: expected 3 conditional action cards, found {len(action_cards)}'
    else:
        frame_card = card

    assert str(frame_card.get('image', '')).endswith('/monsieur-cuisine-connect-frame.svg')

    screen = next(e for e in frame_card['elements'] if e.get('name') == 'Monsieur Cuisine Connect Toque screen')
    m = re.search(r'''const P = (["'])([^"']+)\1;''', screen['custom_fields']['screen'])
    assert m, 'Could not find entity prefix P in screen JS'
    prefix = m.group(2)

    if is_layout_b:
        ro_entity = f'binary_sensor.{prefix}read_only_on_robot'
        assert _has_read_only_guard(actions_cond.get('conditions'), ro_entity), (
            f'{card_path}: outer actions card must guard on {ro_entity} state_not: on'
        )
        seen_actions = set()
        for ac in action_cards:
            assert ac.get('type') == 'conditional', f'{card_path}: action card must be conditional'
            assert _has_read_only_guard(ac.get('conditions'), ro_entity), (
                f'{card_path}: conditional action card must guard on {ro_entity} state_not: on'
            )
            tap = (ac.get('card') or {}).get('tap_action') or {}
            perf = tap.get('perform_action')
            target = ((tap.get('target') or {}).get('entity_id')) or ''
            if perf == 'button.press':
                seen_actions.add(target)
            elif perf == 'toque_companion.remove_waiting_recipe':
                seen_actions.add('remove_waiting_recipe')
        expected_actions = {
            f'button.{prefix}skip_preheat',
            f'button.{prefix}stop_guided_recipe',
            'remove_waiting_recipe',
        }
        assert seen_actions == expected_actions, (
            f'{card_path}: expected actions {sorted(expected_actions)}, found {sorted(seen_actions)}'
        )

    expected = {tmpl.format(p=prefix) for tmpl in EXPECTED_SUFFIXES}
    optional_btns = {tmpl.format(p=prefix) for tmpl in OPTIONAL_FULL_BUTTONS}
    found = set()
    for node in walk(card):
        for k in ('entity', 'entity_id'):
            val = node.get(k)
            if isinstance(val, str):
                found.add(val)
        for t in node.get('triggers_update', []) or []:
            if isinstance(t, str):
                found.add(t)
    missing = (expected | optional_btns) - found
    assert not missing, f'{card_path}: missing entities {sorted(missing)}'

    core_btn_ids = {f'button.{prefix}pause', f'button.{prefix}stop', f'button.{prefix}tare_scale'}
    core_btns = [e for e in frame_card['elements'] if e.get('type') == 'custom:button-card' and e.get('entity') in core_btn_ids]
    assert len(core_btns) == 3, f'{card_path}: expected 3 core buttons, found {len(core_btns)}'
    for b in core_btns:
        assert b['tap_action']['action'] == 'perform-action'
        assert b['tap_action']['perform_action'] == 'button.press'

    cond_btns = [e for e in frame_card['elements'] if e.get('type') == 'custom:button-card' and e.get('entity') in optional_btns]
    expected_cond_count = 3 if is_layout_b else 4
    assert len(cond_btns) == expected_cond_count, (
        f'{card_path}: expected {expected_cond_count} conditional screen buttons, found {len(cond_btns)}'
    )
    if is_layout_b:
        found_cond_ids = {b['entity'] for b in cond_btns}
        assert found_cond_ids == {
            f'button.{prefix}resume',
            f'button.{prefix}dismiss_ended_job',
            f'button.{prefix}skip_preheat',
        }, f'{card_path}: unexpected Layout B screen conditional buttons {sorted(found_cond_ids)}'
    for b in cond_btns:
        assert b['tap_action']['action'] == 'perform-action'
        assert b['tap_action']['perform_action'] == 'button.press'
        assert b.get('style', {}).get('pointer-events') == 'none', (
            f"{card_path}: conditional button {b['entity']} must set style.pointer-events='none'"
        )

    is_fr = 'fr' in card_path.stem.lower()
    payload = {
        'prefix': prefix,
        'is_fr': is_fr,
        'layout': 'B' if is_layout_b else 'A',
        'screen': screen['custom_fields']['screen'][3:-3],
        'drawer': drawer_js,
        'core_buttons': [{'entity': b['entity'], 'label': b['name'], 'svg': b['custom_fields']['btn'][3:-3]} for b in core_btns],
        'cond_buttons': [
            {
                'entity': b['entity'],
                'label': b['name'],
                'svg': b['custom_fields']['btn'][3:-3],
                'display_js': _extract_style_prop(b['styles']['card'], 'display')[3:-3],
                'pe_js': _extract_style_prop(b['styles']['card'], 'pointer-events')[3:-3],
            }
            for b in cond_btns
        ],
    }
    js = r"""
const fs = require('fs');
const t = JSON.parse(fs.readFileSync(0, 'utf8'));
const P = t.prefix;
const screenFn = new Function('states', t.screen);
function baseStates(overrides = {}) {
  const d = {
    ['sensor.' + P + 'status']: { state: 'idle' },
    ['sensor.' + P + 'temperature']: { state: 'unknown' },
    ['sensor.' + P + 'target_temperature']: { state: '0' },
    ['sensor.' + P + 'weight']: { state: '0' },
    ['sensor.' + P + 'speed_level']: { state: '0', attributes: { measured_speed_level: 0, rpm: 0 } },
    ['sensor.' + P + 'time_remaining']: { state: 'unknown', attributes: { unit_of_measurement: 'min' } },
    ['sensor.' + P + 'estimated_end']: { state: 'unknown' },
    ['sensor.' + P + 'program']: { state: 'unknown', attributes: {} },
    ['sensor.' + P + 'current_recipe']: { state: 'unknown', attributes: {} },
    ['sensor.' + P + 'step']: { state: 'unknown' },
    ['sensor.' + P + 'current_step']: { state: 'unknown', attributes: {} },
    ['sensor.' + P + 'waiting_recipe']: { state: 'unknown', attributes: {} },
    ['sensor.' + P + 'last_activity']: { state: 'unknown', attributes: {} },
    ['sensor.' + P + 'base_link']: { state: 'ready', attributes: { mode: 'HARDWARE', standby: false } },
    ['sensor.' + P + 'fault_message']: { state: 'unknown', attributes: {} },
    ['binary_sensor.' + P + 'bowl_present']: { state: 'on' },
    ['binary_sensor.' + P + 'fault']: { state: 'off', attributes: {} },
    ['binary_sensor.' + P + 'heater']: { state: 'off' },
    ['binary_sensor.' + P + 'hot_contents']: { state: 'off' },
    ['binary_sensor.' + P + 'lid_open']: { state: 'off' },
    ['binary_sensor.' + P + 'motor']: { state: 'off' },
    ['binary_sensor.' + P + 'scale_stable']: { state: 'on' },
    ['binary_sensor.' + P + 'preheating']: { state: 'off' },
    ['binary_sensor.' + P + 'standby']: { state: 'off' },
    ['binary_sensor.' + P + 'read_only_on_robot']: { state: 'off' },
    ['image.' + P + 'recipe_photo']: { state: 'unknown', attributes: {} },
    ['button.' + P + 'pause']: { state: 'unavailable' },
    ['button.' + P + 'stop']: { state: 'unavailable' },
    ['button.' + P + 'tare_scale']: { state: 'unknown' },
    ['button.' + P + 'resume']: { state: 'unavailable' },
    ['button.' + P + 'dismiss_ended_job']: { state: 'unavailable' },
    ['button.' + P + 'skip_preheat']: { state: 'unavailable' },
    ['button.' + P + 'stop_guided_recipe']: { state: 'unavailable' },
    ['event.' + P + 'cooking']: { state: 'unknown', attributes: {} },
  };
  return Object.assign(d, overrides);
}
const lockWord = t.is_fr ? 'Lecture seule' : 'Read-only';
const cases = [
  // 1. Idle
  { name: 'idle', states: baseStates(), check: s => { if (s.includes(lockWord)) throw Error('Unexpected lock label in idle'); } },
  // 2. Running manual job with RPM & measured speed
  {
    name: 'running_rpm',
    states: baseStates({
      ['sensor.' + P + 'status']: { state: 'running' },
      ['sensor.' + P + 'temperature']: { state: '95' },
      ['sensor.' + P + 'target_temperature']: { state: '100' },
      ['sensor.' + P + 'weight']: { state: '425' },
      ['sensor.' + P + 'speed_level']: { state: '4', attributes: { measured_speed_level: 4, rpm: 620 } },
      ['sensor.' + P + 'time_remaining']: { state: '12', attributes: { unit_of_measurement: 'min' } },
      ['sensor.' + P + 'estimated_end']: { state: new Date(Date.now() + 720000).toISOString() },
      ['sensor.' + P + 'program']: { state: 'Manual cook', attributes: { kind_label: 'Manual', reverse: true, accessory: 'whisk', phase: 1, phase_count: 2 } },
      ['binary_sensor.' + P + 'heater']: { state: 'on' },
      ['binary_sensor.' + P + 'hot_contents']: { state: 'on' },
      ['binary_sensor.' + P + 'motor']: { state: 'on' },
      ['binary_sensor.' + P + 'scale_stable']: { state: 'off' },
    }),
    check: s => { if (!s.includes('620 rpm')) throw Error('Missing RPM readout'); },
  },
  // 3. Short seconds remaining
  {
    name: 'short_seconds',
    states: baseStates({
      ['sensor.' + P + 'status']: { state: 'running' },
      ['sensor.' + P + 'time_remaining']: { state: '45', attributes: { unit_of_measurement: 's' } },
    }),
  },
  // 4. Paused with lid open
  {
    name: 'paused_lid_open',
    states: baseStates({
      ['sensor.' + P + 'status']: { state: 'paused' },
      ['binary_sensor.' + P + 'lid_open']: { state: 'on' },
    }),
  },
  // 5. Guided recipe with photo, weighing target, and XML-special chars
  {
    name: 'guided_recipe_photo',
    states: baseStates({
      ['sensor.' + P + 'status']: { state: 'running' },
      ['sensor.' + P + 'current_recipe']: { state: "Soup & Stew's <test>", attributes: { servings: 4, waiting_for: 'weigh' } },
      ['sensor.' + P + 'step']: { state: '3/12' },
      ['sensor.' + P + 'current_step']: { state: 'Add water < 500 ml & blend', attributes: { text: 'Add water < 500 ml & blend smoothly until creamy', weigh_grams: 450, weighed_grams: 320 } },
      ['image.' + P + 'recipe_photo']: { state: '2026-12-29T12:00:00+00:00', attributes: { entity_picture: '/api/image_proxy/image.mc?token=abc&v=1', source: 'session' } },
    }),
    check: s => {
      if (!s.includes('3/12')) throw Error('Missing step badge 3/12');
      if (t.layout === 'A') {
        if (!s.includes('320 / 450 g')) throw Error('Missing weighing chip');
        if (!s.includes('token=abc&amp;v=1')) throw Error('Image URL not escaped properly');
      }
    },
  },
  // 6. Guided recipe + read_only_on_robot: on (MUST keep step 3/12 AND show Read-only pill)
  {
    name: 'guided_recipe_read_only',
    states: baseStates({
      ['sensor.' + P + 'status']: { state: 'running' },
      ['sensor.' + P + 'current_recipe']: { state: 'Velouté de potimarron', attributes: { servings: 4 } },
      ['sensor.' + P + 'step']: { state: '3/12' },
      ['sensor.' + P + 'current_step']: { state: 'Blend smoothly at speed 3', attributes: { text: 'Blend smoothly at speed 3 for 1 minute' } },
      ['binary_sensor.' + P + 'read_only_on_robot']: { state: 'on' },
      ['button.' + P + 'stop_guided_recipe']: { state: 'unknown' },
      ['image.' + P + 'recipe_photo']: { state: '2026-12-29T12:00:00+00:00', attributes: { entity_picture: '/api/image_proxy/image.mc', source: 'session' } },
    }),
    check: s => {
      if (!s.includes('3/12')) throw Error('Read-only lock hid step badge 3/12!');
      if (!s.includes(lockWord)) throw Error('Missing read-only pill: ' + lockWord);
    },
  },
  // 7. Steaming preheat
  {
    name: 'preheating',
    states: baseStates({
      ['sensor.' + P + 'status']: { state: 'running' },
      ['sensor.' + P + 'temperature']: { state: '64' },
      ['sensor.' + P + 'target_temperature']: { state: '120' },
      ['sensor.' + P + 'time_remaining']: { state: '15', attributes: { unit_of_measurement: 'min' } },
      ['binary_sensor.' + P + 'preheating']: { state: 'on' },
      ['binary_sensor.' + P + 'heater']: { state: 'on' },
      ['button.' + P + 'skip_preheat']: { state: 'unknown' },
    }),
    check: s => { if (!s.includes('95°C')) throw Error('Missing preheat badge'); },
  },
  // 8. Waiting recipe with photo + metadata attrs
  {
    name: 'waiting_recipe',
    states: baseStates({
      ['sensor.' + P + 'waiting_recipe']: { state: 'Courgette velouté', attributes: { servings: 4, step_count: 6, total_minutes: 35, has_image: true } },
      ['image.' + P + 'recipe_photo']: { state: '2026-12-29T12:00:00+00:00', attributes: { entity_picture: '/api/image_proxy/wait.jpg', source: 'waiting' } },
    }),
    check: s => {
      if (t.layout === 'A') {
        if (!s.includes('35 min')) throw Error('Missing waiting recipe minutes chip');
      } else {
        if (!s.includes('Courgette velouté')) throw Error('Missing waiting recipe title on screen');
      }
    },
  },
  // 9. Deep sleep standby
  {
    name: 'standby',
    states: baseStates({
      ['binary_sensor.' + P + 'standby']: { state: 'on' },
      ['sensor.' + P + 'weight']: { state: 'unknown' },
      ['sensor.' + P + 'base_link']: { state: 'ready', attributes: { mode: 'HARDWARE', standby: true } },
    }),
    check: s => { if (!s.includes('— rpm')) throw Error('Missing standby rpm placeholder'); },
  },
  // 10. Fault banner while guided recipe is active
  {
    name: 'fault_with_recipe',
    states: baseStates({
      ['sensor.' + P + 'status']: { state: 'fault' },
      ['binary_sensor.' + P + 'fault']: { state: 'on', attributes: { code: 'E12' } },
      ['sensor.' + P + 'fault_message']: { state: 'Overheat <E12>' },
      ['sensor.' + P + 'current_recipe']: { state: 'Soup', attributes: {} },
      ['sensor.' + P + 'step']: { state: '2/5' },
    }),
  },
];
const svgs = [];
for (const c of cases) {
  const s = screenFn(c.states);
  if (/NaN|undefined/.test(s)) throw Error('Leaked NaN/undefined in case ' + c.name);
  if (c.check) c.check(s);
  svgs.push(s);
}
for (const b of t.core_buttons) {
  const fn = new Function('entity', b.svg);
  for (const st of ['unavailable', 'unknown', '2026-11-25T13:43:48Z']) {
    const s = fn({ state: st });
    if (/NaN|undefined/.test(s) || !s.includes('>' + b.label + '</text>')) throw Error('Invalid core button SVG: ' + b.entity);
    svgs.push(s);
  }
}
for (const b of t.cond_buttons) {
  const svgFn = new Function('entity', 'states', b.svg);
  const dispFn = new Function('entity', 'states', b.display_js);
  const peFn = new Function('entity', 'states', b.pe_js);
  const s = svgFn({ state: 'unknown' }, baseStates());
  if (/NaN|undefined/.test(s) || !s.includes('>' + b.label + '</text>')) throw Error('Invalid conditional button SVG: ' + b.entity);
  svgs.push(s);
  // Visible when available and not read-only
  const okStates = baseStates({ [b.entity]: { state: 'unknown' } });
  if (dispFn({ state: 'unknown' }, okStates) !== 'block' || peFn({ state: 'unknown' }, okStates) !== 'auto') {
    throw Error('Conditional button should be visible when available: ' + b.entity);
  }
  // Hidden when unavailable
  if (dispFn({ state: 'unavailable' }, baseStates()) !== 'none' || peFn({ state: 'unavailable' }, baseStates()) !== 'none') {
    throw Error('Conditional button should be hidden when unavailable: ' + b.entity);
  }
  // Hidden when read_only_on_robot is on
  const roStates = baseStates({ [b.entity]: { state: 'unknown' }, ['binary_sensor.' + P + 'read_only_on_robot']: { state: 'on' } });
  if (dispFn({ state: 'unknown' }, roStates) !== 'none' || peFn({ state: 'unknown' }, roStates) !== 'none') {
    throw Error('Conditional button must be hidden when read_only_on_robot is on: ' + b.entity);
  }
}
let drawerCasesRun = 0;
if (t.drawer) {
  const drawerFn = new Function('states', t.drawer);
  const lockNote = t.is_fr ? 'Commandes verrouillées sur le robot' : 'Controls locked on robot screen';
  const drawerChecks = [
    {
      name: 'guided_recipe_photo',
      states: cases.find(c => c.name === 'guided_recipe_photo').states,
      check: h => {
        if (!h.includes('3/12')) throw Error('Drawer missing step badge 3/12');
        if (!h.includes('320 / 450 g')) throw Error('Drawer missing weighing target');
        if (!h.includes('token=abc&amp;v=1')) throw Error('Drawer image URL not escaped properly');
      },
    },
    {
      name: 'guided_recipe_read_only',
      states: cases.find(c => c.name === 'guided_recipe_read_only').states,
      check: h => {
        if (!h.includes('3/12')) throw Error('Drawer read-only lock hid step badge 3/12');
        if (!h.includes(lockNote)) throw Error('Drawer missing lock note: ' + lockNote);
      },
    },
    {
      name: 'preheating',
      states: cases.find(c => c.name === 'preheating').states,
      check: h => {
        if (!h.includes('95 °C')) throw Error('Drawer missing 95 °C preheat banner');
      },
    },
    {
      name: 'waiting_recipe',
      states: cases.find(c => c.name === 'waiting_recipe').states,
      check: h => {
        if (!h.includes('35 min')) throw Error('Drawer missing 35 min chip');
      },
    },
  ];
  for (const dc of drawerChecks) {
    const h = drawerFn(dc.states);
    if (/NaN|undefined/.test(h)) throw Error('Leaked NaN/undefined in drawer case ' + dc.name);
    dc.check(h);
    drawerCasesRun++;
  }
}
console.log(JSON.stringify({ cases: cases.length + t.core_buttons.length * 3 + t.cond_buttons.length + drawerCasesRun, drawer_cases: drawerCasesRun, svgs }));
"""
    res = subprocess.run(['node', '-e', js], input=json.dumps(payload), text=True, capture_output=True, check=True)
    parsed = json.loads(res.stdout)
    for svg in parsed['svgs']:
        ET.fromstring(svg)
    return {
        'card': card_path.name,
        'layout': 'B' if is_layout_b else 'A',
        'prefix': prefix,
        'core_entities': len(expected),
        'optional_full_buttons': len(optional_btns),
        'drawer_cases_passed': parsed['drawer_cases'],
        'cases_and_xml_passed': parsed['cases'],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='Validate standalone Toque Companion card YAML and SVG assets.')
    parser.add_argument('cards', nargs='*', help='YAML card files to validate (defaults to all 4 Layout A & B cards)')
    args = parser.parse_args()

    for rel in ('www/toque/monsieur-cuisine-connect-frame.svg', 'www/toque/touch-target.svg'):
        p = PKG_ROOT / rel
        assert p.is_file(), f'Missing asset: {p}'
        ET.fromstring(p.read_text(encoding='utf8'))

    defaults = [
        PKG_ROOT / 'toque-card.yaml',
        PKG_ROOT / 'toque-card-fr.yaml',
        PKG_ROOT / 'toque-card-layout-b.yaml',
        PKG_ROOT / 'toque-card-layout-b-fr.yaml',
    ]
    targets = [Path(c) for c in args.cards] if args.cards else defaults
    results = [validate_card(t) for t in targets]
    print(json.dumps({'svg_assets_valid': 2, 'cards': results}, indent=2))


if __name__ == '__main__':
    main()
