"""Generate a standalone Home Assistant Picture Elements card for Toque Companion (v0.4.0 Layout A)."""
from pathlib import Path
import argparse
import json
import sys
import yaml

# Measured on www/toque/monsieur-cuisine-connect-frame.svg (1200x920)
SCREEN_RECT = {
    'left': 12.3333,
    'top': 25.8696,
    'width': 75.3333,
    'height': 57.6087,
}

I18N = {
    'en': {
        'title': 'Monsieur Cuisine Connect · Toque',
        'idle_sub': 'Standby · Ready to cook',
        'link_ready': 'Base ready',
        'link_arming': 'Arming',
        'link_lost': 'Link lost',
        'link_offline': 'Offline',
        'link_unknown': 'Unknown',
        'link_sleep': 'Deep sleep',
        'st_idle': 'Ready',
        'st_starting': 'Starting',
        'st_running': 'Running',
        'st_paused': 'Paused',
        'st_stopping': 'Stopping…',
        'st_finished': 'Finished',
        'st_aborted': 'Aborted',
        'st_fault': 'Fault',
        'st_standby': 'Standby',
        'st_unavail': 'Unavailable',
        'end_ready': 'Ready',
        'end_prefix': 'Ends ',
        'end_paused': 'Paused',
        'end_finished': 'Finished',
        'end_aborted': 'Aborted',
        'end_preheat': 'Queued · Boiling',
        'end_sleep': 'Sleeping',
        'preheat_badge': 'PREHEAT → 95°C',
        'target_heat_on': 'Heating active',
        'target_hot': 'Hot ≥60°',
        'target_set': 'Target',
        'target_no_heat': 'No heating',
        'heat_on': 'Heater ON',
        'heat_off': 'Heater OFF',
        'spd_motor': 'Motor active',
        'spd_stop': 'Stopped',
        'spd_stir': 'Stir',
        'spd_chop': 'Chop',
        'spd_blend': 'Blend',
        'spd_prefix': 'Motor · ',
        'temp_hot': 'HOT ≥60°',
        'temp_meas': 'measured',
        'temp_cold': 'cold base',
        'temp_offline': 'offline',
        'scale_lbl': 'Scale',
        'scale_stable': '✓ Stable',
        'scale_unstable': '… Unstable',
        'scale_na': 'unavailable',
        'chip_hot': 'HOT ≥60°',
        'chip_lid_open': 'Lid open',
        'chip_lid_closed': 'Lid closed',
        'lock_chip': 'Read-only',
        'sleep_title': 'Base in deep sleep',
        'sleep_sub': 'Touch robot screen to wake · Temp, weight & RPM paused',
        'sleep_badge': 'Standby',
        'src_session': 'Active',
        'src_suspended': 'Paused',
        'src_waiting': 'Waiting',
        'suspended_chip': 'Suspended',
        'ferment_chip': 'Fermentation',
        'serv_unit': 'serv.',
        'steps_unit': 'steps',
        'min_unit': 'min',
        'lbl_dur': 'TIME',
        'lbl_temp': 'TEMPERATURE',
        'lbl_spd': 'SPEED',
        'dir_rev': '↺ Reverse',
        'dir_fwd': '↻ Forward',
        'acc_whisk': 'Whisk',
        'acc_blade': 'Blade',
        'pill_lid': 'Lid',
        'pill_lid_open': 'Open',
        'pill_lid_closed': 'Closed',
        'pill_bowl': 'Bowl',
        'pill_bowl_on': 'Present',
        'pill_bowl_off': 'Missing',
        'pill_motor': 'Motor',
        'pill_motor_on': 'Active',
        'pill_motor_off': 'Off',
        'pill_heat': 'Heater',
        'pill_heat_on': 'Active',
        'pill_heat_off': 'Off',
        'step_prefix': 'Step ',
        'recipe_lbl': 'Recipe',
        'recipe_wait': 'Waiting: ',
        'recipe_sub': 'Guided recipe in progress',
        'wait_prefix': 'Recipe ready: ',
        'wait_badge': 'Waiting',
        'wait_sub': 'Selected on robot screen',
        'last_prefix': 'Last activity: ',
        'last_badge': 'History',
        'last_sub': 'Previous session ended',
        'fault_default': 'Fault detected',
        'phase_prefix': 'Phase ',
        'btn_pause': 'Pause',
        'btn_stop': 'Stop',
        'btn_tare': 'Tare',
        'btn_resume': 'Resume',
        'btn_clear': 'Clear',
        'btn_skip': 'Skip preheat',
        'btn_stop_recipe': 'Stop recipe',
        'drawer_title_active': 'Active guided recipe',
        'drawer_title_wait': 'Waiting on robot screen',
        'drawer_title_preheat': 'Steaming preheat in progress',
        'preheat_banner': 'Steaming preheat active — countdown begins at boiling (95 °C, max 10 min).',
        'weigh_lbl': 'Weighing target',
        'photo_ready': 'Photo ready',
        'lock_note': 'Controls locked on robot screen',
        'btn_remove_wait': 'Remove waiting',
        'btn_stop_recipe_long': 'Stop recipe',
        'btn_skip_long': 'Skip preheat',
    },
    'fr': {
        'title': 'Monsieur Cuisine Connect · Toque',
        'idle_sub': 'En veille · Prêt à cuisiner',
        'link_ready': 'Base prête',
        'link_arming': 'Initialisation',
        'link_lost': 'Lien perdu',
        'link_offline': 'Hors ligne',
        'link_unknown': 'Inconnu',
        'link_sleep': 'Veille prof.',
        'st_idle': 'Prêt',
        'st_starting': 'Démarrage',
        'st_running': 'En cours',
        'st_paused': 'En pause',
        'st_stopping': 'Arrêt…',
        'st_finished': 'Terminé',
        'st_aborted': 'Interrompu',
        'st_fault': 'Erreur',
        'st_standby': 'Veille',
        'st_unavail': 'Indisponible',
        'end_ready': 'Prêt',
        'end_prefix': 'Fin ',
        'end_paused': 'En pause',
        'end_finished': 'Terminé',
        'end_aborted': 'Interrompu',
        'end_preheat': 'En attente · Ébull.',
        'end_sleep': 'Endormie',
        'preheat_badge': 'PRÉCH. → 95°C',
        'target_heat_on': 'Chauffe active',
        'target_hot': 'Chaud ≥60°',
        'target_set': 'Consigne',
        'target_no_heat': 'Sans chauffe',
        'heat_on': 'Chauffe ON',
        'heat_off': 'Chauffe OFF',
        'spd_motor': 'Moteur actif',
        'spd_stop': 'Arrêt',
        'spd_stir': 'Mélanger',
        'spd_chop': 'Hacher',
        'spd_blend': 'Mixer',
        'spd_prefix': 'Moteur · ',
        'temp_hot': 'CHAUD ≥60°',
        'temp_meas': 'mesuré',
        'temp_cold': 'base froide',
        'temp_offline': 'hors ligne',
        'scale_lbl': 'Balance',
        'scale_stable': '✓ Stable',
        'scale_unstable': '… Instable',
        'scale_na': 'indisponible',
        'chip_hot': 'CHAUD ≥60°',
        'chip_lid_open': 'Couvercle ouvert',
        'chip_lid_closed': 'Couvercle fermé',
        'lock_chip': 'Lecture seule',
        'sleep_title': 'Base en veille profonde',
        'sleep_sub': 'Touchez l’écran du robot pour réveiller',
        'sleep_badge': 'Veille',
        'src_session': 'En cours',
        'src_suspended': 'Suspendue',
        'src_waiting': 'En attente',
        'suspended_chip': 'Suspendue',
        'ferment_chip': 'Fermentation',
        'serv_unit': 'parts',
        'steps_unit': 'étapes',
        'min_unit': 'min',
        'lbl_dur': 'DURÉE',
        'lbl_temp': 'TEMPÉRATURE',
        'lbl_spd': 'VITESSE',
        'dir_rev': '↺ Sens inverse',
        'dir_fwd': '↻ Sens normal',
        'acc_whisk': 'Fouet',
        'acc_blade': 'Lame',
        'pill_lid': 'Couvercle',
        'pill_lid_open': 'Ouvert',
        'pill_lid_closed': 'Fermé',
        'pill_bowl': 'Bol',
        'pill_bowl_on': 'Présent',
        'pill_bowl_off': 'Absent',
        'pill_motor': 'Moteur',
        'pill_motor_on': 'Actif',
        'pill_motor_off': 'Arrêt',
        'pill_heat': 'Chauffe',
        'pill_heat_on': 'Active',
        'pill_heat_off': 'Arrêt',
        'step_prefix': 'Étape ',
        'recipe_lbl': 'Recette',
        'recipe_wait': 'En attente : ',
        'recipe_sub': 'Recette guidée en cours',
        'wait_prefix': 'Recette prête : ',
        'wait_badge': 'En attente',
        'wait_sub': 'Sélectionnée sur l’écran du robot',
        'last_prefix': 'Dernière activité : ',
        'last_badge': 'Historique',
        'last_sub': 'Session précédente terminée',
        'fault_default': 'Défaut détecté',
        'phase_prefix': 'Phase ',
        'btn_pause': 'Pause',
        'btn_stop': 'Stop',
        'btn_tare': 'Tare',
        'btn_resume': 'Repr.',
        'btn_clear': 'OK',
        'btn_skip': 'Passer préch.',
        'btn_stop_recipe': 'Arrêter',
        'drawer_title_active': 'Recette guidée en cours',
        'drawer_title_wait': 'En attente sur l’écran du robot',
        'drawer_title_preheat': 'Préchauffage vapeur en cours',
        'preheat_banner': 'Préchauffage vapeur en cours — le décompte démarre à ébullition (95 °C, 10 min max).',
        'weigh_lbl': 'Pesée cible',
        'photo_ready': 'Photo dispo',
        'lock_note': 'Commandes verrouillées sur le robot',
        'btn_remove_wait': 'Retirer l’attente',
        'btn_stop_recipe_long': 'Arrêter la recette',
        'btn_skip_long': 'Passer le préchauffage',
    },
}

BUTTON_ICONS = {
    'pause': '<rect x="33" y="14" width="6" height="20" rx="2" fill="${fg}"/><rect x="45" y="14" width="6" height="20" rx="2" fill="${fg}"/>',
    'stop': '<rect x="32" y="14" width="20" height="20" rx="3" fill="${fg}"/>',
    'tare': '<path d="M27 25 h30 M42 14 v11 M31 25 l-3 7 h6 z M53 25 l-3 7 h6 z M35 35 h14" fill="none" stroke="${fg}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
    'resume': '<path d="M34 14 l20 10 l-20 10 z" fill="${fg}"/>',
    'clear': '<path d="M30 25 l8 8 l16 -16" fill="none" stroke="${fg}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>',
}


def make_entities(prefix: str) -> dict[str, str]:
    return {
        'status': f'sensor.{prefix}status',
        'temperature': f'sensor.{prefix}temperature',
        'target_temperature': f'sensor.{prefix}target_temperature',
        'weight': f'sensor.{prefix}weight',
        'speed_level': f'sensor.{prefix}speed_level',
        'time_remaining': f'sensor.{prefix}time_remaining',
        'estimated_end': f'sensor.{prefix}estimated_end',
        'program': f'sensor.{prefix}program',
        'current_recipe': f'sensor.{prefix}current_recipe',
        'step': f'sensor.{prefix}step',
        'current_step': f'sensor.{prefix}current_step',
        'waiting_recipe': f'sensor.{prefix}waiting_recipe',
        'last_activity': f'sensor.{prefix}last_activity',
        'base_link': f'sensor.{prefix}base_link',
        'fault_message': f'sensor.{prefix}fault_message',
        'bowl_present': f'binary_sensor.{prefix}bowl_present',
        'fault': f'binary_sensor.{prefix}fault',
        'heater': f'binary_sensor.{prefix}heater',
        'hot_contents': f'binary_sensor.{prefix}hot_contents',
        'lid_open': f'binary_sensor.{prefix}lid_open',
        'motor': f'binary_sensor.{prefix}motor',
        'scale_stable': f'binary_sensor.{prefix}scale_stable',
        'preheating': f'binary_sensor.{prefix}preheating',
        'standby': f'binary_sensor.{prefix}standby',
        'read_only': f'binary_sensor.{prefix}read_only_on_robot',
        'recipe_image': f'image.{prefix}recipe_photo',
        'pause': f'button.{prefix}pause',
        'stop': f'button.{prefix}stop',
        'tare': f'button.{prefix}tare_scale',
        'resume': f'button.{prefix}resume',
        'clear': f'button.{prefix}dismiss_ended_job',
        'stop_recipe': f'button.{prefix}stop_guided_recipe',
        'skip_preheat': f'button.{prefix}skip_preheat',
        'cooking': f'event.{prefix}cooking',
    }


def screen_box(x0: float, y0: float, x1: float, y1: float) -> tuple[str, str, str, str]:
    cx = SCREEN_RECT['left'] + ((x0 + x1) / 2.0 / 1024.0) * SCREEN_RECT['width']
    cy = SCREEN_RECT['top'] + ((y0 + y1) / 2.0 / 600.0) * SCREEN_RECT['height']
    w = ((x1 - x0) / 1024.0) * SCREEN_RECT['width']
    h = ((y1 - y0) / 600.0) * SCREEN_RECT['height']
    return f'{cx:.4f}%', f'{cy:.4f}%', f'{w:.4f}%', f'{h:.4f}%'


def build_screen_js(prefix: str, lang: str, layout: str = 'A') -> str:
    t_json = json.dumps(I18N[lang], ensure_ascii=False)
    if layout not in ('A', 'B'):
        raise ValueError(f'Unsupported layout: {layout}')
    is_b = layout == 'B'
    card_comment = (
        '// Classic Layout B cards end at y=406 above the compact context bar (y=420..508)'
        if is_b
        else '// Telemetry cards always end at y=330 so the expanded Layout A context card (y=342..510) never overlaps'
    )
    card_h_expr = 'const cardH = hasFault ? 312 : 332;' if is_b else 'const cardH = hasFault ? 236 : 256;'
    dur_badge_y_expr = 'const durBadgeY = cardY + 186;' if is_b else 'const durBadgeY = cardY + 148;'
    val_y = 120 if is_b else 98
    sub_y = 158 if is_b else 128
    val_size = '56' if is_b else '48'
    sub_size = '16.5' if is_b else '15.5'
    ctx_geom_js = (
        """// Classic compact Layout B context bar (x=24..682, y=420..508)
const ctxY = 420;
const ctxH = 88;"""
        if is_b
        else """// Expanded Layout A recipe preview & context card (x=24..682, y=342..510)
const ctxY = 342;
const ctxH = 168;"""
    )
    ro_pill_js = (
        """// Read-only pill sits bottom-right of the compact context bar; Step X/Y badge stays top-right
const readOnlyPill = readOnlyOn
  ? `<rect x="532" y="472" width="136" height="28" rx="14" fill="rgba(255,193,77,0.16)" stroke="#FFC14D" stroke-width="1.3"/>
     <text x="600" y="490" text-anchor="middle" fill="#FFC14D" font-size="12" font-weight="700" font-family="sans-serif">🔒 ${esc(trunc(T.lock_chip, 14))}</text>`
  : '';"""
        if is_b
        else """// Bottom-right mutually exclusive slot (x=532..668, y=462..494):
// Read-only badge renders here when locked; otherwise the slot hosts the Full-mode Stop recipe button overlay
const readOnlyPill = readOnlyOn
  ? `<rect x="532" y="462" width="136" height="32" rx="16" fill="rgba(255,193,77,0.16)" stroke="#FFC14D" stroke-width="1.3"/>
     <text x="600" y="483" text-anchor="middle" fill="#FFC14D" font-size="12.5" font-weight="700" font-family="sans-serif">🔒 ${esc(trunc(T.lock_chip, 14))}</text>`
  : '';"""
    )
    ctx_svg_block = (
        """<rect x="24" y="${ctxY}" width="658" height="${ctxH}" rx="16" fill="#131D2E" stroke="#2A3A55" stroke-width="1.5"/>
<text x="42" y="${ctxY + 34}" fill="#F3F5F9" font-size="18.5" font-weight="700" font-family="sans-serif">${esc(trunc(ctxLine1, 36))}</text>
${ctxBadge ? `<rect x="518" y="${ctxY + 14}" width="150" height="28" rx="14" fill="${ctxBadgeBg}" stroke="${ctxBadgeColor}" stroke-width="1.1"/><text x="593" y="${ctxY + 33}" text-anchor="middle" fill="${ctxBadgeColor}" font-size="12.5" font-weight="700" font-family="sans-serif">${esc(ctxBadge)}</text>` : ''}
<text x="42" y="${ctxY + 66}" fill="#9CA8BC" font-size="14.5" font-family="sans-serif">${esc(trunc((recipeName && validStr(curStepAttrs.machine_summary)) ? curStepAttrs.machine_summary : ctxBody, readOnlyOn ? 44 : 64))}</text>
${readOnlyPill}"""
        if is_b
        else """<rect x="24" y="${ctxY}" width="658" height="${ctxH}" rx="18" fill="#131D2E" stroke="#2A3A55" stroke-width="1.5"/>
${photoSvg}
<text x="${tx}" y="${ctxY + 38}" fill="#F3F5F9" font-size="19" font-weight="700" font-family="sans-serif">${esc(trunc(ctxLine1, titleMax))}</text>
${ctxBadge ? `<rect x="518" y="${ctxY + 14}" width="150" height="28" rx="14" fill="${ctxBadgeBg}" stroke="${ctxBadgeColor}" stroke-width="1.1"/><text x="593" y="${ctxY + 33}" text-anchor="middle" fill="${ctxBadgeColor}" font-size="12.5" font-weight="700" font-family="sans-serif">${esc(ctxBadge)}</text>` : ''}
${bodyLines[0] ? `<text x="${tx}" y="${ctxY + 70}" fill="#C7D2E2" font-size="14" font-family="sans-serif">${esc(bodyLines[0])}</text>` : ''}
${bodyLines[1] ? `<text x="${tx}" y="${ctxY + 92}" fill="#9CA8BC" font-size="14" font-family="sans-serif">${esc(bodyLines[1])}</text>` : ''}
${chipsSvg}
${readOnlyPill}"""
    )
    return """[[[
const P = """ + json.dumps(prefix) + """;
const T = """ + t_json + """;
const s = k => states['sensor.' + P + k];
const b = k => states['binary_sensor.' + P + k];
const e = k => states['event.' + P + k];
const img = k => states['image.' + P + k];
const validStr = v => typeof v === 'string' && v.trim() !== '' && !['unknown', 'unavailable', 'none', 'null'].includes(v.trim().toLowerCase());
const num = obj => {
  const raw = obj?.state;
  const n = Number(raw);
  return typeof raw === 'string' && raw.trim() !== '' && Number.isFinite(n) ? n : null;
};
const esc = v => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
const trunc = (v, n) => { const t = String(v ?? '').trim(); return t.length > n ? t.slice(0, n - 1) + '…' : t; };
const wrapLines = (text, maxChars, maxLines) => {
  const words = String(text ?? '').trim().split(/\\s+/).filter(Boolean);
  if (!words.length) return [];
  const lines = [];
  let cur = '';
  let i = 0;
  while (i < words.length && lines.length < maxLines) {
    const w = words[i];
    const next = cur ? cur + ' ' + w : w;
    if (next.length <= maxChars) {
      cur = next;
      i++;
    } else if (!cur) {
      lines.push(trunc(w, maxChars));
      i++;
    } else {
      lines.push(cur);
      cur = '';
    }
  }
  if (cur && lines.length < maxLines) {
    lines.push(cur);
  }
  if (i < words.length && lines.length === maxLines) {
    lines[maxLines - 1] = trunc(lines[maxLines - 1] + ' ' + words.slice(i).join(' '), maxChars);
  }
  return lines;
};

const statusRaw = (s('status')?.state || 'unknown').toLowerCase();
const linkObj = s('base_link');
const linkRaw = (linkObj?.state || 'unknown').toLowerCase();
const linkMode = validStr(linkObj?.attributes?.mode) ? String(linkObj.attributes.mode).trim().toUpperCase() : '';
const standbyOn = b('standby')?.state === 'on' || linkObj?.attributes?.standby === true;
const readOnlyOn = b('read_only_on_robot')?.state === 'on';

const baseLinkLabel = validStr(linkObj?.attributes?.label) ? linkObj.attributes.label :
  ({ready: T.link_ready, arming: T.link_arming, lost: T.link_lost, offline: T.link_offline}[linkRaw] || T.link_unknown);
const linkLabel = standbyOn ? T.link_sleep : baseLinkLabel;
const linkPillText = linkMode ? `${trunc(linkLabel, 12)} · ${linkMode}` : trunc(linkLabel, 19);
const linkColor = standbyOn ? '#8B9BB4' : linkRaw === 'ready' ? '#3DDC97' : linkRaw === 'arming' ? '#FFC14D' : linkRaw === 'lost' || linkRaw === 'offline' ? '#FF5A5F' : '#66738A';

const statusMeta = (standbyOn && statusRaw === 'idle')
  ? [T.st_standby, '#8B9BB4']
  : ({
      idle: [T.st_idle, '#3DDC97'],
      starting: [T.st_starting, '#FF8A3D'],
      running: [T.st_running, '#FF8A3D'],
      paused: [T.st_paused, '#FFC14D'],
      stopping: [T.st_stopping, '#FF8A3D'],
      finished: [T.st_finished, '#3DDC97'],
      aborted: [T.st_aborted, '#FFC14D'],
      fault: [T.st_fault, '#FF5A5F'],
    }[statusRaw] || [T.st_unavail, '#66738A']);

const temp = num(s('temperature'));
const target = num(s('target_temperature'));
const speedObj = s('speed_level');
const speed = num(speedObj);
const rpmAttr = typeof speedObj?.attributes?.rpm === 'number' && Number.isFinite(speedObj.attributes.rpm) ? Math.round(speedObj.attributes.rpm) : null;
const measuredSpd = typeof speedObj?.attributes?.measured_speed_level === 'number' && Number.isFinite(speedObj.attributes.measured_speed_level) ? Math.round(speedObj.attributes.measured_speed_level) : null;
const weight = num(s('weight'));
const remObj = s('time_remaining');
const remVal = num(remObj);
const remUnit = String(remObj?.attributes?.unit_of_measurement || 'min').toLowerCase();
let remSec = remVal !== null ? Math.max(0, Math.round(remUnit.startsWith('min') ? remVal * 60 : remVal)) : null;
const estRaw = s('estimated_end')?.state;
const estMs = validStr(estRaw) ? Date.parse(estRaw) : NaN;
if (remSec === null && Number.isFinite(estMs) && ['starting', 'running'].includes(statusRaw)) {
  remSec = Math.max(0, Math.round((estMs - Date.now()) / 1000));
}

const bowlOn = b('bowl_present')?.state === 'on';
const lidOpen = b('lid_open')?.state === 'on';
const motorOn = b('motor')?.state === 'on';
const heaterOn = b('heater')?.state === 'on';
const hotOn = b('hot_contents')?.state === 'on';
const scaleStable = b('scale_stable')?.state === 'on';
const faultOn = b('fault')?.state === 'on' || statusRaw === 'fault';
const faultMsgObj = s('fault_message');
const faultText = validStr(faultMsgObj?.state) ? faultMsgObj.state : validStr(b('fault')?.attributes?.message) ? b('fault').attributes.message : '';
const faultCode = faultMsgObj?.attributes?.code ?? b('fault')?.attributes?.code ?? null;

const progObj = s('program');
const progName = validStr(progObj?.state) ? progObj.state : '';
const progAttrs = progObj?.attributes || {};
const preheatOn = b('preheating')?.state === 'on' || progAttrs.preheating === true;
const fermentOn = progAttrs.ferment === true;
const reverseOn = progAttrs.reverse === true;
const accessoryRaw = String(progAttrs.accessory || '').toLowerCase();
const isWhisk = accessoryRaw.includes('whisk') || accessoryRaw.includes('fouet');
const phaseStr = (progAttrs.phase && progAttrs.phase_count) ? `${T.phase_prefix}${progAttrs.phase}/${progAttrs.phase_count}` : '';

const recipeObj = s('current_recipe');
const recipeName = validStr(recipeObj?.state) ? recipeObj.state : '';
const recipeAttrs = recipeObj?.attributes || {};
const recipeSuspended = recipeAttrs.suspended === true;
const stepLabel = validStr(s('step')?.state) ? s('step').state : '';
const curStepObj = s('current_step');
const curStepAttrs = curStepObj?.attributes || {};
const curStepText = validStr(curStepAttrs.text) ? curStepAttrs.text : validStr(curStepObj?.state) ? curStepObj.state : '';
const waitObj = s('waiting_recipe');
const waitRecipe = validStr(waitObj?.state) ? waitObj.state : '';
const waitAttrs = waitObj?.attributes || {};
const lastActObj = s('last_activity');
const lastAct = validStr(lastActObj?.state) ? lastActObj.state : '';
const cookEv = e('cooking')?.attributes?.event_type;

const recipeImgObj = img('recipe_photo');
const recipeImgUrl = (validStr(recipeImgObj?.state) && validStr(recipeImgObj?.attributes?.entity_picture)) ? recipeImgObj.attributes.entity_picture : '';
const recipeImgSrc = recipeImgObj?.attributes?.source || '';

const activeRun = ['starting', 'running'].includes(statusRaw);
const activePause = statusRaw === 'paused';

let durText = '—';
if (!standbyOn && remSec !== null && (remSec > 0 || activeRun || activePause)) {
  if (remSec >= 3600) {
    const h = Math.floor(remSec / 3600);
    const m = Math.floor((remSec % 3600) / 60);
    durText = h + 'h' + String(m).padStart(2, '0');
  } else {
    const m = Math.floor(remSec / 60);
    const sec = remSec % 60;
    durText = String(m).padStart(2, '0') + ':' + String(sec).padStart(2, '0');
  }
}
let endText = standbyOn ? T.end_sleep : T.end_ready;
if (!standbyOn && preheatOn && !Number.isFinite(estMs)) {
  endText = T.end_preheat;
} else if (!standbyOn && Number.isFinite(estMs)) {
  const dt = new Date(estMs);
  endText = T.end_prefix + String(dt.getHours()).padStart(2, '0') + ':' + String(dt.getMinutes()).padStart(2, '0');
} else if (!standbyOn && activePause) {
  endText = validStr(progAttrs.pause_label) ? trunc(progAttrs.pause_label, 20) : T.end_paused;
} else if (!standbyOn && statusRaw === 'finished') {
  endText = T.end_finished;
} else if (!standbyOn && statusRaw === 'aborted') {
  endText = T.end_aborted;
}

const targetText = (!standbyOn && target !== null && target > 0) ? Math.round(target) + '°' : '—';
const targetSub = heaterOn ? T.target_heat_on : hotOn ? T.target_hot : (!standbyOn && target !== null && target > 0) ? T.target_set : T.target_no_heat;
const targetSubColor = heaterOn ? '#FF8A3D' : hotOn ? '#FF5A5F' : '#9CA8BC';

const speedNum = (!standbyOn && speed !== null) ? Math.max(0, Math.min(10, Math.round(speed))) : 0;
const barSpeedNum = (!standbyOn && measuredSpd !== null && measuredSpd > 0) ? Math.max(0, Math.min(10, measuredSpd)) : speedNum;
const speedDisplay = standbyOn ? '—' : String(speedNum);
const speedMode = speedNum === 0 ? T.spd_stop : speedNum <= 3 ? T.spd_stir : speedNum <= 6 ? T.spd_chop : T.spd_blend;
const speedDesc = motorOn ? (speedNum > 0 ? T.spd_prefix + speedMode : T.spd_motor) : speedMode;
const speedSubColor = motorOn ? '#5CC8FF' : '#9CA8BC';

const tempKnown = !standbyOn && temp !== null && temp > 0;
const tempDisplay = standbyOn ? '—' : (tempKnown ? Math.round(temp) + '°' : (linkRaw === 'ready' ? '<37°' : '—'));
const tempSub = standbyOn ? T.st_standby : (hotOn ? T.temp_hot : tempKnown ? T.temp_meas : (linkRaw === 'ready' ? T.temp_cold : T.temp_offline));
const tempArcPct = tempKnown ? Math.max(0, Math.min(1, temp / 130)) : 0;
const ringLen = 490.088;
const ringOffset = ringLen * (1 - tempArcPct);
const ringColor = (heaterOn || hotOn || (tempKnown && temp >= 60)) ? '#FF8A3D' : '#5CC8FF';

let targetTick = '';
if (!standbyOn && target !== null && target > 0) {
  const deg = 135 + 270 * Math.max(0, Math.min(1, target / 130));
  const rad = deg * Math.PI / 180;
  const x1 = (850 + 93 * Math.cos(rad)).toFixed(1);
  const y1 = (224 + 93 * Math.sin(rad)).toFixed(1);
  const x2 = (850 + 115 * Math.cos(rad)).toFixed(1);
  const y2 = (224 + 115 * Math.sin(rad)).toFixed(1);
  targetTick = `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="#F3F5F9" stroke-width="3.5" stroke-linecap="round"/>`;
}

let rpmBars = '';
for (let i = 1; i <= 10; i++) {
  const bx = 774 + (i - 1) * 15.5;
  const bh = 10 + i * 1.8;
  const by = 334 - bh;
  const lit = i <= barSpeedNum && (motorOn || activeRun || activePause) && !standbyOn;
  const fill = lit ? (heaterOn ? '#FF8A3D' : '#5CC8FF') : '#223048';
  rpmBars += `<rect x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="11" height="${bh.toFixed(1)}" rx="3" fill="${fill}"/>`;
}
const rpmReadout = standbyOn ? '— rpm' : (rpmAttr !== null ? `${rpmAttr} rpm` : '');
const rpmColor = (!standbyOn && rpmAttr !== null && rpmAttr > 0) ? '#5CC8FF' : '#8B9BB4';

const weightKnown = !standbyOn && weight !== null;
const weightText = weightKnown ? Math.round(weight) + ' g' : '—';
const scaleTag = weightKnown ? (scaleStable ? T.scale_stable : T.scale_unstable) : T.scale_na;
const scaleColor = weightKnown ? (scaleStable ? '#3DDC97' : '#FFC14D') : '#8B9BB4';

const durStroke = preheatOn ? '#FFC14D' : activeRun ? '#FF8A3D' : activePause ? '#FFC14D' : '#2A3A55';
const durStrokeW = (activeRun || activePause || preheatOn) ? 2.5 : 1.5;
const tempStroke = heaterOn ? '#FF8A3D' : '#2A3A55';
const tempStrokeW = heaterOn ? 2.5 : 1.5;
const spdStroke = motorOn ? '#5CC8FF' : '#2A3A55';
const spdStrokeW = motorOn ? 2.5 : 1.5;

const hasFault = faultOn || !!faultText;
const faultBanner = hasFault ? `<g>
  <rect x="24" y="62" width="658" height="26" rx="8" fill="#3B151D" stroke="#FF5A5F" stroke-width="1.5"/>
  <text x="40" y="80" fill="#FFD6D8" font-size="13" font-weight="600" font-family="sans-serif">⚠ ${esc(trunc(faultText || T.fault_default, 60))}${faultCode !== null ? ' (' + esc(faultCode) + ')' : ''}</text>
</g>` : '';

""" + card_comment + """
const cardY = hasFault ? 94 : 74;
""" + card_h_expr + """
""" + dur_badge_y_expr + """
const durBadge = preheatOn
  ? `<rect x="38" y="${durBadgeY}" width="182" height="28" rx="14" fill="rgba(255,193,77,0.18)" stroke="#FFC14D" stroke-width="1.2"/>
     <text x="129" y="${durBadgeY + 19}" text-anchor="middle" fill="#FFC14D" font-size="12" font-weight="700" font-family="sans-serif">▲ ${esc(T.preheat_badge)}</text>`
  : phaseStr
    ? `<rect x="42" y="${durBadgeY}" width="128" height="28" rx="14" fill="#1A2639" stroke="#2A3A55"/>
       <text x="106" y="${durBadgeY + 19}" text-anchor="middle" fill="#5CC8FF" font-size="13" font-weight="600" font-family="sans-serif">${esc(phaseStr)}</text>`
    : fermentOn
      ? `<rect x="42" y="${durBadgeY}" width="136" height="28" rx="14" fill="rgba(61,220,151,0.14)" stroke="#3DDC97" stroke-width="1.1"/>
         <text x="110" y="${durBadgeY + 19}" text-anchor="middle" fill="#3DDC97" font-size="12" font-weight="600" font-family="sans-serif">${esc(T.ferment_chip)}</text>`
      : '';

const chipTempFill = hotOn ? '#3D151B' : '#1A2639';
const chipTempStroke = hotOn ? '#FF5A5F' : '#2A3A55';
const chipTempText = standbyOn ? '— °C' : (hotOn ? T.chip_hot : (tempKnown ? Math.round(temp) + ' °C' : '<37 °C'));
const chipTempCol = standbyOn ? '#8B9BB4' : (hotOn ? '#FF8084' : '#F3F5F9');

const chipLidFill = lidOpen ? '#3B2D12' : '#1A2639';
const chipLidStroke = lidOpen ? '#FFC14D' : '#2A3A55';
const chipLidText = lidOpen ? T.chip_lid_open : T.chip_lid_closed;
const chipLidCol = lidOpen ? '#FFC14D' : '#9CA8BC';

const standbyChip = standbyOn
  ? `<rect x="278" y="18" width="132" height="36" rx="18" fill="#1A2639" stroke="#5A6A85" stroke-width="1.5"/>
     <text x="344" y="41" text-anchor="middle" fill="#B6C2D6" font-size="13.5" font-weight="600" font-family="sans-serif">☾ ${esc(T.st_standby)}</text>`
  : '';

""" + ctx_geom_js + """
let ctxLine1 = T.title;
let ctxBody = T.idle_sub;
let ctxBadge = '';
let ctxBadgeColor = '#FF8A3D';
let ctxBadgeBg = 'rgba(255,138,61,0.18)';
let ctxChips = [];
let showPhoto = false;
let photoSourceLabel = '';

if (recipeName) {
  showPhoto = true;
  photoSourceLabel = recipeSuspended ? T.src_suspended : (recipeImgSrc === 'waiting' ? T.src_waiting : T.src_session);
  ctxLine1 = recipeName;
  // Keep Step 3/7 badge even when robot is locked read-only
  ctxBadge = stepLabel ? T.step_prefix + trunc(stepLabel, 10) : T.recipe_lbl;
  ctxBadgeColor = recipeSuspended ? '#FFC14D' : '#FF8A3D';
  ctxBadgeBg = recipeSuspended ? 'rgba(255,193,77,0.16)' : 'rgba(255,138,61,0.18)';
  ctxBody = curStepText || (validStr(curStepAttrs.weigh_label) ? curStepAttrs.weigh_label : validStr(recipeAttrs.waiting_for) ? T.recipe_wait + recipeAttrs.waiting_for : T.recipe_sub);
  if (recipeSuspended) ctxChips.push(T.suspended_chip);
  if (typeof curStepAttrs.weigh_grams === 'number' && curStepAttrs.weigh_grams > 0) {
    const wg = typeof curStepAttrs.weighed_grams === 'number' ? `${Math.round(curStepAttrs.weighed_grams)} / ` : '';
    ctxChips.push(`${wg}${Math.round(curStepAttrs.weigh_grams)} g`);
  }
  if (typeof recipeAttrs.servings === 'number' && recipeAttrs.servings > 0) {
    ctxChips.push(`${recipeAttrs.servings} ${T.serv_unit}`);
  }
  if (validStr(curStepAttrs.machine_summary)) {
    ctxChips.push(trunc(curStepAttrs.machine_summary, 24));
  } else if (validStr(recipeAttrs.waiting_for)) {
    ctxChips.push(trunc(recipeAttrs.waiting_for, 20));
  }
} else if (waitRecipe) {
  showPhoto = true;
  photoSourceLabel = T.src_waiting;
  ctxLine1 = waitRecipe;
  ctxBadge = T.wait_badge;
  ctxBadgeColor = '#5CC8FF';
  ctxBadgeBg = 'rgba(92,200,255,0.16)';
  ctxBody = T.wait_sub;
  if (typeof waitAttrs.servings === 'number' && waitAttrs.servings > 0) ctxChips.push(`${waitAttrs.servings} ${T.serv_unit}`);
  if (typeof waitAttrs.step_count === 'number' && waitAttrs.step_count > 0) ctxChips.push(`${waitAttrs.step_count} ${T.steps_unit}`);
  if (typeof waitAttrs.total_minutes === 'number' && waitAttrs.total_minutes > 0) ctxChips.push(`${waitAttrs.total_minutes} ${T.min_unit}`);
} else if (progName) {
  ctxLine1 = progName;
  ctxBadge = validStr(progAttrs.kind_label) ? trunc(progAttrs.kind_label, 14) : '';
  ctxBody = validStr(progAttrs.pause_label) ? progAttrs.pause_label : validStr(progAttrs.end_reason) ? progAttrs.end_reason : (phaseStr || statusMeta[0]);
  if (preheatOn) ctxChips.push(T.preheat_badge);
  if (phaseStr) ctxChips.push(phaseStr);
} else if (standbyOn) {
  ctxLine1 = T.sleep_title;
  ctxBadge = T.sleep_badge;
  ctxBadgeColor = '#8B9BB4';
  ctxBadgeBg = 'rgba(139,155,180,0.14)';
  ctxBody = T.sleep_sub;
  ctxChips.push(T.sleep_badge);
} else if (lastAct) {
  ctxLine1 = T.last_prefix + lastAct;
  ctxBadge = validStr(lastActObj?.attributes?.outcome) ? trunc(lastActObj.attributes.outcome, 14) : T.last_badge;
  ctxBody = validStr(lastActObj?.attributes?.summary) ? lastActObj.attributes.summary : T.last_sub;
} else if (validStr(cookEv)) {
  ctxBadge = trunc(cookEv, 16);
}

const tx = showPhoto ? 196 : 42;
const titleMax = showPhoto ? 27 : 42;
const lineMax = showPhoto ? 44 : 68;
const bodyLines = wrapLines(ctxBody, lineMax, 2);

const photoSvg = showPhoto ? `
  <clipPath id="tqThumbClip"><rect x="36" y="${ctxY + 12}" width="144" height="144" rx="14"/></clipPath>
  <rect x="36" y="${ctxY + 12}" width="144" height="144" rx="14" fill="#1A2639"/>
  <g transform="translate(84, ${ctxY + 58})" fill="none" stroke="#3B4D6B" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">
    <path d="M12 30 v12 h24 v-12"/>
    <path d="M10 30 a10 10 0 1 1 8 -16 a12 12 0 0 1 16 0 a10 10 0 1 1 4 16 z"/>
  </g>
  ${recipeImgUrl ? `<g clip-path="url(#tqThumbClip)"><image href="${esc(recipeImgUrl)}" x="36" y="${ctxY + 12}" width="144" height="144" preserveAspectRatio="xMidYMid slice" onerror="this.setAttribute('display','none')"/></g>` : ''}
  <rect x="36" y="${ctxY + 12}" width="144" height="144" rx="14" fill="none" stroke="${ctxBadgeColor}" stroke-opacity="0.55" stroke-width="1.5"/>
  ${photoSourceLabel ? `<rect x="44" y="${ctxY + 20}" width="${Math.max(58, photoSourceLabel.length * 7 + 16)}" height="22" rx="11" fill="rgba(7,14,27,0.82)"/>
  <text x="${44 + Math.max(58, photoSourceLabel.length * 7 + 16) / 2}" y="${ctxY + 35}" text-anchor="middle" fill="#F3F5F9" font-size="11.5" font-weight="600" font-family="sans-serif">${esc(photoSourceLabel)}</text>` : ''}
` : '';

let chipX = tx;
const maxChipRight = 524;
const chipsSvg = ctxChips.slice(0, 3).map(label => {
  const cw = Math.max(60, label.length * 7.1 + 20);
  if (chipX + cw > maxChipRight) return '';
  const svg = `<rect x="${chipX.toFixed(0)}" y="${ctxY + 122}" width="${cw.toFixed(0)}" height="28" rx="14" fill="#1A2639" stroke="#2A3A55" stroke-width="1"/>
  <text x="${(chipX + cw / 2).toFixed(0)}" y="${ctxY + 140}" text-anchor="middle" fill="#CBD5E1" font-size="12" font-weight="600" font-family="sans-serif">${esc(label)}</text>`;
  chipX += cw + 8;
  return svg;
}).join('');

""" + ro_pill_js + """

const pills = [
  [T.pill_lid, lidOpen ? T.pill_lid_open : T.pill_lid_closed, lidOpen ? '#FFC14D' : '#3DDC97', 24],
  [T.pill_bowl, bowlOn ? T.pill_bowl_on : T.pill_bowl_off, bowlOn ? '#3DDC97' : '#FF5A5F', 192],
  [T.pill_motor, motorOn ? T.pill_motor_on : T.pill_motor_off, motorOn ? '#5CC8FF' : '#66738A', 360],
  [T.pill_heat, heaterOn ? T.pill_heat_on : T.pill_heat_off, heaterOn ? '#FF8A3D' : '#66738A', 528],
];
const pillsSvg = pills.map(([lbl, val, col, px]) => `
  <rect x="${px}" y="524" width="154" height="52" rx="14" fill="#131D2E" stroke="#2A3A55" stroke-width="1.5"/>
  <circle cx="${px + 18}" cy="544" r="5" fill="${col}"/>
  <text x="${px + 30}" y="546" fill="#9CA8BC" font-size="13" font-weight="600" font-family="sans-serif">${esc(lbl)}</text>
  <text x="${px + 30}" y="566" fill="#F3F5F9" font-size="16" font-weight="600" font-family="sans-serif">${esc(val)}</text>
`).join('');

const screenOpacity = standbyOn ? '0.72' : '1';
return `<svg viewBox="0 0 1024 600" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Toque interface ${esc(statusMeta[0])}" style="opacity:${screenOpacity}">
<defs>
  <linearGradient id="tqBg" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0%" stop-color="#16294A"/>
    <stop offset="52%" stop-color="#0D1A31"/>
    <stop offset="100%" stop-color="#070E1B"/>
  </linearGradient>
</defs>
<rect width="1024" height="600" fill="url(#tqBg)"/>

<circle cx="38" cy="36" r="7" fill="${statusMeta[1]}"/>
<text x="54" y="43" fill="#F3F5F9" font-size="24" font-weight="600" font-family="sans-serif">Toque</text>
<rect x="132" y="19" width="136" height="34" rx="17" fill="#1A2639" stroke="#2A3A55" stroke-width="1.5"/>
<text x="200" y="41" text-anchor="middle" fill="${statusMeta[1]}" font-size="15" font-weight="600" font-family="sans-serif">${esc(statusMeta[0])}</text>
${standbyChip}

<rect x="424" y="18" width="142" height="36" rx="18" fill="${chipTempFill}" stroke="${chipTempStroke}" stroke-width="1.5"/>
<text x="495" y="41" text-anchor="middle" fill="${chipTempCol}" font-size="14.5" font-weight="600" font-family="sans-serif">${esc(chipTempText)}</text>

<rect x="576" y="18" width="160" height="36" rx="18" fill="${chipLidFill}" stroke="${chipLidStroke}" stroke-width="1.5"/>
<text x="656" y="41" text-anchor="middle" fill="${chipLidCol}" font-size="14" font-weight="600" font-family="sans-serif">${esc(chipLidText)}</text>

<rect x="746" y="18" width="254" height="36" rx="18" fill="#1A2639" stroke="#2A3A55" stroke-width="1.5"/>
<circle cx="766" cy="36" r="5.5" fill="${linkColor}"/>
<text x="780" y="41" fill="#F3F5F9" font-size="13.5" font-weight="600" font-family="sans-serif">${esc(linkPillText)}</text>

${faultBanner}

<rect x="24" y="${cardY}" width="210" height="${cardH}" rx="20" fill="#131D2E" stroke="${durStroke}" stroke-width="${durStrokeW}"/>
<circle cx="48" cy="${cardY + 32}" r="8.5" fill="none" stroke="${preheatOn ? '#FFC14D' : '#FF8A3D'}" stroke-width="2"/>
<path d="M48 ${cardY + 27} v5 l3.5 2" fill="none" stroke="${preheatOn ? '#FFC14D' : '#FF8A3D'}" stroke-width="2" stroke-linecap="round"/>
<text x="66" y="${cardY + 38}" fill="#9CA8BC" font-size="15.5" font-weight="700" letter-spacing="0.8" font-family="sans-serif">${esc(T.lbl_dur)}</text>
<text x="42" y="${cardY + """ + str(val_y) + """}" fill="#F3F5F9" font-size=\"""" + val_size + """\" font-weight="300" font-family="sans-serif">${esc(durText)}</text>
<text x="42" y="${cardY + """ + str(sub_y) + """}" fill="${preheatOn ? '#FFC14D' : '#9CA8BC'}" font-size=\"""" + sub_size + """\" font-family="sans-serif">${esc(endText)}</text>
${durBadge}

<rect x="248" y="${cardY}" width="210" height="${cardH}" rx="20" fill="#131D2E" stroke="${tempStroke}" stroke-width="${tempStrokeW}"/>
<text x="270" y="${cardY + 38}" fill="#9CA8BC" font-size="15" font-weight="700" letter-spacing="0.6" font-family="sans-serif">${esc(T.lbl_temp)}</text>
<text x="266" y="${cardY + """ + str(val_y) + """}" fill="#F3F5F9" font-size=\"""" + val_size + """\" font-weight="300" font-family="sans-serif">${esc(targetText)}</text>
<text x="266" y="${cardY + """ + str(sub_y) + """}" fill="${targetSubColor}" font-size=\"""" + sub_size + """\" font-weight="${heaterOn || hotOn ? '600' : '400'}" font-family="sans-serif">${esc(targetSub)}</text>
<rect x="266" y="${cardY + cardH - 48}" width="174" height="36" rx="14" fill="${heaterOn ? 'rgba(255,138,61,0.18)' : '#1A2639'}" stroke="${heaterOn ? '#FF8A3D' : '#2A3A55'}"/>
<text x="353" y="${cardY + cardH - 24}" text-anchor="middle" fill="${heaterOn ? '#FF8A3D' : '#9CA8BC'}" font-size="15" font-weight="600" font-family="sans-serif">${esc(heaterOn ? T.heat_on : T.heat_off)}</text>

<rect x="472" y="${cardY}" width="210" height="${cardH}" rx="20" fill="#131D2E" stroke="${spdStroke}" stroke-width="${spdStrokeW}"/>
<text x="494" y="${cardY + 38}" fill="#9CA8BC" font-size="15.5" font-weight="700" letter-spacing="0.8" font-family="sans-serif">${esc(T.lbl_spd)}</text>
<text x="490" y="${cardY + """ + str(val_y) + """}" fill="#F3F5F9" font-size=\"""" + val_size + """\" font-weight="300" font-family="sans-serif">${esc(speedDisplay)}</text>
<text x="490" y="${cardY + """ + str(sub_y) + """}" fill="${speedSubColor}" font-size=\"""" + sub_size + """\" font-weight="${motorOn ? '600' : '400'}" font-family="sans-serif">${esc(speedDesc)}</text>
<rect x="490" y="${cardY + cardH - 88}" width="174" height="34" rx="17" fill="${reverseOn ? '#FF8A3D' : '#1A2639'}" stroke="${reverseOn ? '#FF8A3D' : '#2A3A55'}"/>
<text x="577" y="${cardY + cardH - 66}" text-anchor="middle" fill="${reverseOn ? '#070E1B' : '#F3F5F9'}" font-size="14.5" font-weight="600" font-family="sans-serif">${esc(reverseOn ? T.dir_rev : T.dir_fwd)}</text>
<rect x="490" y="${cardY + cardH - 46}" width="174" height="34" rx="17" fill="#1A2639" stroke="#2A3A55"/>
<text x="577" y="${cardY + cardH - 24}" text-anchor="middle" fill="#9CA8BC" font-size="14.5" font-weight="600" font-family="sans-serif">${esc(isWhisk ? T.acc_whisk : T.acc_blade)}</text>

<rect x="700" y="74" width="300" height="502" rx="22" fill="#131D2E" stroke="#2A3A55" stroke-width="1.5"/>
<path d="M 776.46 297.54 A 104 104 0 1 1 923.54 297.54" fill="none" stroke="#223048" stroke-width="14" stroke-linecap="round"/>
<path d="M 776.46 297.54 A 104 104 0 1 1 923.54 297.54" fill="none" stroke="${ringColor}" stroke-width="14" stroke-linecap="round" stroke-dasharray="${ringLen.toFixed(3)} 653.451" stroke-dashoffset="${ringOffset.toFixed(3)}"/>
${targetTick}
<text x="850" y="226" text-anchor="middle" fill="#F3F5F9" font-size="${tempKnown ? '56' : '44'}" font-weight="300" font-family="sans-serif">${esc(tempDisplay)}</text>
<text x="850" y="258" text-anchor="middle" fill="${hotOn ? '#FF5A5F' : '#9CA8BC'}" font-size="16.5" font-weight="${hotOn ? '700' : '400'}" font-family="sans-serif">${esc(tempSub)}</text>
${rpmBars}
${rpmReadout ? `<text x="850" y="360" text-anchor="middle" fill="${rpmColor}" font-size="14" font-weight="600" font-family="sans-serif">${esc(rpmReadout)}</text>` : ''}

<line x1="726" y1="382" x2="974" y2="382" stroke="#223048" stroke-width="1.5"/>
<text x="850" y="414" text-anchor="middle" fill="#F3F5F9" font-size="22" font-weight="400" font-family="sans-serif">${esc(T.scale_lbl)} : ${esc(weightText)}</text>
<text x="850" y="442" text-anchor="middle" fill="${scaleColor}" font-size="15" font-weight="600" font-family="sans-serif">${esc(scaleTag)}</text>

""" + ctx_svg_block + """

${pillsSvg}
</svg>`;
]]]"""


def toque_button(entities: dict[str, str], key: str, label: str,
                 x0: float, y0: float, x1: float, y1: float,
                 active_bg: str, active_fg: str, active_border: str) -> dict:
    entity = entities[key]
    left, top, width, height = screen_box(x0, y0, x1, y1)
    icon_svg = BUTTON_ICONS[key]
    btn_js = f"""[[[
const off = entity?.state === 'unavailable';
const bg = off ? '#223048' : '{active_bg}';
const bd = off ? '#2A3A55' : '{active_border}';
const fg = off ? '#66738A' : '{active_fg}';
const op = off ? '0.45' : '1';
return `<svg viewBox="0 0 84 68" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{label}" style="opacity:${{op}}">
<rect x="2" y="2" width="80" height="64" rx="18" fill="${{bg}}" stroke="${{bd}}" stroke-width="2"/>
{icon_svg}
<text x="42" y="56" text-anchor="middle" fill="${{fg}}" font-size="17.5" font-weight="700" font-family="sans-serif">{label}</text>
</svg>`;
]]]"""
    return {
        'type': 'custom:button-card',
        'entity': entity,
        'name': label,
        'show_name': False,
        'show_icon': False,
        'triggers_update': [entity, entities['read_only'], entities['status'], entities['base_link']],
        'tap_action': {
            'action': 'perform-action',
            'perform_action': 'button.press',
            'target': {'entity_id': entity},
        },
        'hold_action': {'action': 'more-info', 'entity': entity},
        'style': {'left': left, 'top': top, 'width': width, 'height': height, 'z-index': 25},
        'styles': {
            'card': [
                {'height': '100%'},
                {'padding': '0'},
                {'border': '0'},
                {'background': 'transparent'},
                {'box-shadow': 'none'},
                {'cursor': "[[[ return entity?.state === 'unavailable' ? 'default' : 'pointer'; ]]]"},
            ],
            'grid': [{'display': 'block'}, {'height': '100%'}],
            'custom_fields': {'btn': [{'width': '100%'}, {'height': '100%'}]},
        },
        'custom_fields': {'btn': btn_js},
    }


def conditional_toque_button(
    entities: dict[str, str],
    key: str,
    label: str,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    svg_js: str,
    extra_triggers: list[str] | None = None,
) -> dict:
    entity = entities[key]
    ro = entities['read_only']
    left, top, width, height = screen_box(x0, y0, x1, y1)
    vis_expr = f"const ro = states['{ro}']?.state === 'on'; const show = !!entity && entity.state !== 'unavailable' && !ro;"
    triggers = [entity, ro, entities['status'], entities['base_link'], *(extra_triggers or [])]
    return {
        'type': 'custom:button-card',
        'entity': entity,
        'name': label,
        'show_name': False,
        'show_icon': False,
        'triggers_update': list(dict.fromkeys(triggers)),
        'tap_action': {
            'action': 'perform-action',
            'perform_action': 'button.press',
            'target': {'entity_id': entity},
        },
        'hold_action': {'action': 'more-info', 'entity': entity},
        'style': {
            'left': left,
            'top': top,
            'width': width,
            'height': height,
            'z-index': 26,
            'pointer-events': 'none',
        },
        'styles': {
            'card': [
                {'display': f"[[[ {vis_expr} return show ? 'block' : 'none'; ]]]"},
                {'pointer-events': f"[[[ {vis_expr} return show ? 'auto' : 'none'; ]]]"},
                {'height': '100%'},
                {'padding': '0'},
                {'border': '0'},
                {'background': 'transparent'},
                {'box-shadow': 'none'},
                {'cursor': 'pointer'},
            ],
            'grid': [{'display': 'block'}, {'height': '100%'}],
            'custom_fields': {'btn': [{'width': '100%'}, {'height': '100%'}]},
        },
        'custom_fields': {'btn': svg_js},
    }


def screen_hit(entities: dict[str, str], asset_base: str, key: str, title: str,
               x0: float, y0: float, x1: float, y1: float) -> dict:
    left, top, width, height = screen_box(x0, y0, x1, y1)
    entity = entities[key]
    return {
        'type': 'image',
        'image': f'{asset_base}/touch-target.svg',
        'filter': 'none',
        'title': title,
        'tap_action': {'action': 'more-info', 'entity': entity},
        'hold_action': {'action': 'more-info', 'entity': entity},
        'style': {'left': left, 'top': top, 'width': width, 'height': height, 'z-index': 24, 'cursor': 'pointer'},
    }


def build_card(prefix: str = 'monsieur_cuisine_connect_', lang: str = 'en', asset_base: str = '/local/toque') -> dict:
    asset_base = asset_base.rstrip('/')
    t = I18N[lang]
    entities = make_entities(prefix)
    all_entities = list(entities.values())

    def dock_overlay_svg(label: str, icon_key: str, bg: str, fg: str, bd: str) -> str:
        icon_svg = BUTTON_ICONS[icon_key].replace('${fg}', fg)
        return (
            f'[[[\nreturn `<svg viewBox="0 0 84 68" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" '
            f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{label}">\n'
            f'<rect x="2" y="2" width="80" height="64" rx="18" fill="{bg}" stroke="{bd}" stroke-width="2"/>\n'
            f'{icon_svg}\n'
            f'<text x="42" y="56" text-anchor="middle" fill="{fg}" font-size="17" font-weight="700" font-family="sans-serif">{label}</text>\n'
            f'</svg>`;\n]]]'
        )

    skip_svg = (
        f'[[[\nreturn `<svg viewBox="0 0 178 36" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" '
        f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{t["btn_skip"]}">\n'
        f'<rect x="1.5" y="1.5" width="175" height="33" rx="16.5" fill="#FFC14D" stroke="#FFD980" stroke-width="1.5"/>\n'
        f'<path d="M22 12 l8 6 l-8 6 z M30 12 l8 6 l-8 6 z" fill="#070E1B"/>\n'
        f'<text x="98" y="23" text-anchor="middle" fill="#070E1B" font-size="14" font-weight="700" font-family="sans-serif">{t["btn_skip"]}</text>\n'
        f'</svg>`;\n]]]'
    )
    stop_recipe_svg = (
        f'[[[\nreturn `<svg viewBox="0 0 136 32" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" '
        f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{t["btn_stop_recipe"]}">\n'
        f'<rect x="1" y="1" width="134" height="30" rx="15" fill="rgba(255,90,95,0.18)" stroke="#FF5A5F" stroke-width="1.4"/>\n'
        f'<rect x="15" y="11" width="10" height="10" rx="2" fill="#FF8084"/>\n'
        f'<text x="76" y="21" text-anchor="middle" fill="#FF8084" font-size="13" font-weight="700" font-family="sans-serif">{t["btn_stop_recipe"]}</text>\n'
        f'</svg>`;\n]]]'
    )

    elements = [
        {
            'type': 'custom:button-card',
            'entity': entities['status'],
            'name': 'Monsieur Cuisine Connect Toque screen',
            'show_name': False,
            'show_icon': False,
            'triggers_update': all_entities,
            'update_timer': '30s',
            'tap_action': {'action': 'none'},
            'hold_action': {'action': 'none'},
            'style': {
                'left': f"{SCREEN_RECT['left']:.4f}%",
                'top': f"{SCREEN_RECT['top']:.4f}%",
                'width': f"{SCREEN_RECT['width']:.4f}%",
                'height': f"{SCREEN_RECT['height']:.4f}%",
                'transform-origin': '0 0',
                'transform': 'none',
                'z-index': 14,
                'pointer-events': 'none',
            },
            'styles': {
                'card': [
                    {'background': '#070E1B'},
                    {'border': '0'},
                    {'border-radius': '4px'},
                    {'box-shadow': 'none'},
                    {'padding': '0'},
                    {'height': '100%'},
                    {'overflow': 'hidden'},
                ],
                'grid': [{'display': 'block'}, {'height': '100%'}],
                'custom_fields': {'screen': [{'width': '100%'}, {'height': '100%'}]},
            },
            'custom_fields': {'screen': build_screen_js(prefix, lang)},
        },
        # Core Safe-mode buttons (always present; dimmed when unavailable)
        toque_button(entities, 'pause', t['btn_pause'], 716, 488, 800, 558, '#FF8A3D', '#070E1B', '#FF8A3D'),
        toque_button(entities, 'stop', t['btn_stop'], 808, 488, 892, 558, '#FF5A5F', '#FFFFFF', '#FF5A5F'),
        toque_button(entities, 'tare', t['btn_tare'], 900, 488, 984, 558, '#223048', '#5CC8FF', '#5CC8FF'),
        # Optional Full-mode contextual buttons (hidden & click-through when absent/unavailable/read-only)
        conditional_toque_button(
            entities, 'resume', t['btn_resume'], 716, 488, 800, 558,
            dock_overlay_svg(t['btn_resume'], 'resume', '#3DDC97', '#070E1B', '#3DDC97'),
        ),
        conditional_toque_button(
            entities, 'clear', t['btn_clear'], 808, 488, 892, 558,
            dock_overlay_svg(t['btn_clear'], 'clear', '#223048', '#5CC8FF', '#5CC8FF'),
        ),
        conditional_toque_button(
            entities, 'skip_preheat', t['btn_skip'], 40, 286, 218, 322,
            skip_svg, extra_triggers=[entities['preheating']],
        ),
        conditional_toque_button(
            entities, 'stop_recipe', t['btn_stop_recipe'], 532, 462, 668, 494,
            stop_recipe_svg, extra_triggers=[entities['current_recipe']],
        ),
        # Transparent more-info hit targets aligned to Layout A geometry
        screen_hit(entities, asset_base, 'status', 'Toque status', 18, 12, 270, 62),
        screen_hit(entities, asset_base, 'standby', 'Deep sleep standby', 278, 14, 410, 58),
        screen_hit(entities, asset_base, 'hot_contents', 'Bowl temperature alert', 424, 14, 566, 58),
        screen_hit(entities, asset_base, 'lid_open', 'Lid state', 576, 14, 736, 58),
        screen_hit(entities, asset_base, 'base_link', 'Base link', 746, 14, 1004, 58),
        screen_hit(entities, asset_base, 'time_remaining', 'Remaining time', 24, 74, 234, 330),
        screen_hit(entities, asset_base, 'target_temperature', 'Target temperature', 248, 74, 458, 330),
        screen_hit(entities, asset_base, 'speed_level', 'Speed level', 472, 74, 682, 330),
        screen_hit(entities, asset_base, 'temperature', 'Measured bowl temperature', 706, 80, 994, 376),
        screen_hit(entities, asset_base, 'weight', 'Scale weight', 706, 386, 994, 476),
        screen_hit(entities, asset_base, 'recipe_image', 'Recipe photo', 36, 354, 180, 498),
        screen_hit(entities, asset_base, 'current_recipe', 'Recipe / program context', 190, 342, 526, 510),
        screen_hit(entities, asset_base, 'read_only', 'Read-only status', 532, 462, 668, 494),
        screen_hit(entities, asset_base, 'lid_open', 'Lid status pill', 24, 524, 178, 576),
        screen_hit(entities, asset_base, 'bowl_present', 'Bowl status pill', 192, 524, 346, 576),
        screen_hit(entities, asset_base, 'motor', 'Motor status pill', 360, 524, 514, 576),
        screen_hit(entities, asset_base, 'heater', 'Heater status pill', 528, 524, 682, 576),
    ]
    return {
        'type': 'picture-elements',
        'image': f'{asset_base}/monsieur-cuisine-connect-frame.svg',
        'elements': elements,
    }


def build_drawer_js(prefix: str, lang: str) -> str:
    t_json = json.dumps(I18N[lang], ensure_ascii=False)
    return """[[[
const P = """ + json.dumps(prefix) + """;
const T = """ + t_json + """;
const s = k => states['sensor.' + P + k];
const b = k => states['binary_sensor.' + P + k];
const img = k => states['image.' + P + k];
const validStr = v => typeof v === 'string' && v.trim() !== '' && !['unknown', 'unavailable', 'none', 'null'].includes(v.trim().toLowerCase());
const num = obj => {
  const raw = obj?.state;
  const n = Number(raw);
  return typeof raw === 'string' && raw.trim() !== '' && Number.isFinite(n) ? n : null;
};
const esc = v => String(v ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');

const readOnlyOn = b('read_only_on_robot')?.state === 'on';
const preheatOn = b('preheating')?.state === 'on' || s('program')?.attributes?.preheating === true;
const weight = num(s('weight'));

const recipeObj = s('current_recipe');
const recipeName = validStr(recipeObj?.state) ? recipeObj.state : '';
const recipeAttrs = recipeObj?.attributes || {};
const recipeSuspended = recipeAttrs.suspended === true;
const stepLabel = validStr(s('step')?.state) ? s('step').state : '';
const curStepObj = s('current_step');
const curStepAttrs = curStepObj?.attributes || {};
const curStepText = validStr(curStepAttrs.text) ? curStepAttrs.text : validStr(curStepObj?.state) ? curStepObj.state : '';

const waitObj = s('waiting_recipe');
const waitName = validStr(waitObj?.state) ? waitObj.state : '';
const waitAttrs = waitObj?.attributes || {};

const recipeImgObj = img('recipe_photo');
const recipeImgUrl = (validStr(recipeImgObj?.state) && validStr(recipeImgObj?.attributes?.entity_picture)) ? recipeImgObj.attributes.entity_picture : '';
const recipeImgSrc = recipeImgObj?.attributes?.source || '';

const isSession = !!recipeName;
const title = isSession ? recipeName : waitName;
const sourceLabel = isSession
  ? (recipeSuspended ? T.src_suspended : (recipeImgSrc === 'waiting' ? T.src_waiting : T.src_session))
  : T.src_waiting;
const drawerLabel = preheatOn
  ? T.drawer_title_preheat
  : (isSession ? T.drawer_title_active : T.drawer_title_wait);

// Keep Step X/Y badge visible even when robot-side read-only lock is active
const badgeText = isSession
  ? (stepLabel ? `${T.step_prefix}${stepLabel}` : T.recipe_lbl)
  : T.wait_badge;
const accent = (preheatOn || readOnlyOn)
  ? '#FFC14D'
  : (isSession ? '#FF8A3D' : '#5CC8FF');

const bodyText = isSession
  ? (curStepText || (validStr(curStepAttrs.weigh_label) ? curStepAttrs.weigh_label : (validStr(recipeAttrs.waiting_for) ? T.recipe_wait + recipeAttrs.waiting_for : T.recipe_sub)))
  : T.wait_sub;

const chips = [];
if (isSession) {
  if (recipeSuspended) chips.push(T.suspended_chip);
  if (typeof recipeAttrs.servings === 'number' && recipeAttrs.servings > 0) chips.push(`${recipeAttrs.servings} ${T.serv_unit}`);
  if (typeof recipeAttrs.step_count === 'number' && recipeAttrs.step_count > 0) chips.push(`${recipeAttrs.step_count} ${T.steps_unit}`);
  if (validStr(recipeAttrs.waiting_for)) chips.push(recipeAttrs.waiting_for);
  if (validStr(curStepAttrs.machine_summary)) chips.push(curStepAttrs.machine_summary);
} else {
  if (typeof waitAttrs.servings === 'number' && waitAttrs.servings > 0) chips.push(`${waitAttrs.servings} ${T.serv_unit}`);
  if (typeof waitAttrs.step_count === 'number' && waitAttrs.step_count > 0) chips.push(`${waitAttrs.step_count} ${T.steps_unit}`);
  if (typeof waitAttrs.total_minutes === 'number' && waitAttrs.total_minutes > 0) chips.push(`${waitAttrs.total_minutes} ${T.min_unit}`);
  if (waitAttrs.has_image === true || recipeImgUrl) chips.push(T.photo_ready);
}

const weighTarget = (isSession && typeof curStepAttrs.weigh_grams === 'number' && Number.isFinite(curStepAttrs.weigh_grams) && curStepAttrs.weigh_grams > 0)
  ? Math.round(curStepAttrs.weigh_grams)
  : 0;
const weighedVal = (typeof curStepAttrs.weighed_grams === 'number' && Number.isFinite(curStepAttrs.weighed_grams))
  ? Math.max(0, Math.round(curStepAttrs.weighed_grams))
  : (weight !== null ? Math.max(0, Math.round(weight)) : 0);
const weighPct = weighTarget > 0 ? Math.max(0, Math.min(100, Math.round((weighedVal / weighTarget) * 100))) : 0;

const preheatHtml = preheatOn
  ? `<div style="border-radius:8px;padding:8px 12px;font-size:12.5px;font-weight:600;background:rgba(255,193,77,0.14);color:#FFD980;border:1px solid rgba(255,193,77,0.4);">▲ ${esc(T.preheat_banner)}</div>`
  : '';

const weighHtml = weighTarget > 0
  ? `<div style="display:flex;flex-direction:column;gap:4px;">
      <div style="display:flex;justify-content:space-between;font-size:12px;color:#9CA8BC;">
        <span>${esc(validStr(curStepAttrs.weigh_label) ? curStepAttrs.weigh_label : T.weigh_lbl)}</span>
        <span style="font-family:monospace;font-weight:700;color:#3DDC97;">${weighedVal} / ${weighTarget} g (${weighPct}%)</span>
      </div>
      <div style="width:100%;height:8px;border-radius:999px;background:#223048;overflow:hidden;">
        <div style="height:100%;width:${weighPct}%;border-radius:999px;background:linear-gradient(90deg,#3DDC97,#5CC8FF);"></div>
      </div>
    </div>`
  : '';

const chipsHtml = chips.map(c =>
  `<span style="padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;background:#1A2639;color:#CBD5E1;border:1px solid #2A3A55;">${esc(c)}</span>`
).join('');

const lockHtml = readOnlyOn
  ? `<span style="padding:4px 10px;border-radius:999px;font-size:12px;font-weight:700;background:rgba(255,193,77,0.16);color:#FFC14D;border:1px solid rgba(255,193,77,0.55);">🔒 ${esc(T.lock_note)}</span>`
  : '';

const photoTag = recipeImgUrl
  ? `<img src="${esc(recipeImgUrl)}" alt="${esc(title)}" style="position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block;" onerror="this.style.display='none'" />`
  : '';

return `<div style="display:flex;flex-wrap:wrap;gap:16px;align-items:stretch;text-align:left;color:#F3F5F9;font-family:sans-serif;width:100%;box-sizing:border-box;">
  <div style="flex:0 0 210px;max-width:100%;aspect-ratio:4/3;border-radius:12px;overflow:hidden;position:relative;background:#1A2639;border:1.5px solid ${accent}88;display:flex;align-items:center;justify-content:center;">
    <svg viewBox="0 0 64 64" width="54" height="54" fill="none" stroke="#3B4D6B" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M18 36 v14 h28 v-14"/>
      <path d="M16 36 a11 11 0 1 1 9 -18 a13 13 0 0 1 18 0 a11 11 0 1 1 5 18 z"/>
    </svg>
    ${photoTag}
    <span style="position:absolute;top:8px;left:8px;padding:2px 9px;border-radius:999px;font-size:11.5px;font-weight:700;background:rgba(7,14,27,0.84);color:#F3F5F9;">${esc(sourceLabel)}</span>
  </div>
  <div style="flex:1 1 260px;min-width:0;display:flex;flex-direction:column;justify-content:space-between;gap:10px;">
    <div style="display:flex;flex-direction:column;gap:6px;">
      <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;">
        <span style="font-size:11.5px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;color:#9CA8BC;">${esc(drawerLabel)}</span>
        <span style="padding:3px 11px;border-radius:999px;font-size:12px;font-weight:700;background:${accent}28;color:${accent};border:1px solid ${accent}66;">${esc(badgeText)}</span>
      </div>
      <div style="font-size:18px;font-weight:700;color:#F3F5F9;line-height:1.25;">${esc(title)}</div>
      <div style="font-size:13.5px;color:#C7D2E2;line-height:1.45;white-space:normal;">${esc(bodyText)}</div>
    </div>
    ${preheatHtml}
    ${weighHtml}
    <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:8px;padding-top:2px;">
      <div style="display:flex;flex-wrap:wrap;gap:6px;">${chipsHtml}</div>
      ${lockHtml}
    </div>
  </div>
</div>`;
]]]"""


def build_layout_b_card(prefix: str = 'monsieur_cuisine_connect_', lang: str = 'en', asset_base: str = '/local/toque') -> dict:
    asset_base = asset_base.rstrip('/')
    t = I18N[lang]
    entities = make_entities(prefix)
    all_entities = list(entities.values())

    def dock_overlay_svg(label: str, icon_key: str, bg: str, fg: str, bd: str) -> str:
        icon_svg = BUTTON_ICONS[icon_key].replace('${fg}', fg)
        return (
            f'[[[\nreturn `<svg viewBox="0 0 84 68" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" '
            f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{label}">\n'
            f'<rect x="2" y="2" width="80" height="64" rx="18" fill="{bg}" stroke="{bd}" stroke-width="2"/>\n'
            f'{icon_svg}\n'
            f'<text x="42" y="56" text-anchor="middle" fill="{fg}" font-size="17" font-weight="700" font-family="sans-serif">{label}</text>\n'
            f'</svg>`;\n]]]'
        )

    skip_svg = (
        f'[[[\nreturn `<svg viewBox="0 0 178 36" width="100%" height="100%" preserveAspectRatio="xMidYMid meet" '
        f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{t["btn_skip"]}">\n'
        f'<rect x="1.5" y="1.5" width="175" height="33" rx="16.5" fill="#FFC14D" stroke="#FFD980" stroke-width="1.5"/>\n'
        f'<path d="M22 12 l8 6 l-8 6 z M30 12 l8 6 l-8 6 z" fill="#070E1B"/>\n'
        f'<text x="98" y="23" text-anchor="middle" fill="#070E1B" font-size="14" font-weight="700" font-family="sans-serif">{t["btn_skip"]}</text>\n'
        f'</svg>`;\n]]]'
    )

    frame_elements = [
        {
            'type': 'custom:button-card',
            'entity': entities['status'],
            'name': 'Monsieur Cuisine Connect Toque screen',
            'show_name': False,
            'show_icon': False,
            'triggers_update': all_entities,
            'update_timer': '30s',
            'tap_action': {'action': 'none'},
            'hold_action': {'action': 'none'},
            'style': {
                'left': f"{SCREEN_RECT['left']:.4f}%",
                'top': f"{SCREEN_RECT['top']:.4f}%",
                'width': f"{SCREEN_RECT['width']:.4f}%",
                'height': f"{SCREEN_RECT['height']:.4f}%",
                'transform-origin': '0 0',
                'transform': 'none',
                'z-index': 14,
                'pointer-events': 'none',
            },
            'styles': {
                'card': [
                    {'background': '#070E1B'},
                    {'border': '0'},
                    {'border-radius': '4px'},
                    {'box-shadow': 'none'},
                    {'padding': '0'},
                    {'height': '100%'},
                    {'overflow': 'hidden'},
                ],
                'grid': [{'display': 'block'}, {'height': '100%'}],
                'custom_fields': {'screen': [{'width': '100%'}, {'height': '100%'}]},
            },
            'custom_fields': {'screen': build_screen_js(prefix, lang, layout='B')},
        },
        toque_button(entities, 'pause', t['btn_pause'], 716, 488, 800, 558, '#FF8A3D', '#070E1B', '#FF8A3D'),
        toque_button(entities, 'stop', t['btn_stop'], 808, 488, 892, 558, '#FF5A5F', '#FFFFFF', '#FF5A5F'),
        toque_button(entities, 'tare', t['btn_tare'], 900, 488, 984, 558, '#223048', '#5CC8FF', '#5CC8FF'),
        conditional_toque_button(
            entities, 'resume', t['btn_resume'], 716, 488, 800, 558,
            dock_overlay_svg(t['btn_resume'], 'resume', '#3DDC97', '#070E1B', '#3DDC97'),
        ),
        conditional_toque_button(
            entities, 'clear', t['btn_clear'], 808, 488, 892, 558,
            dock_overlay_svg(t['btn_clear'], 'clear', '#223048', '#5CC8FF', '#5CC8FF'),
        ),
        conditional_toque_button(
            entities, 'skip_preheat', t['btn_skip'], 40, 358, 218, 394,
            skip_svg, extra_triggers=[entities['preheating']],
        ),
        screen_hit(entities, asset_base, 'status', 'Toque status', 18, 12, 270, 62),
        screen_hit(entities, asset_base, 'standby', 'Deep sleep standby', 278, 14, 410, 58),
        screen_hit(entities, asset_base, 'hot_contents', 'Bowl temperature alert', 424, 14, 566, 58),
        screen_hit(entities, asset_base, 'lid_open', 'Lid state', 576, 14, 736, 58),
        screen_hit(entities, asset_base, 'base_link', 'Base link', 746, 14, 1004, 58),
        screen_hit(entities, asset_base, 'time_remaining', 'Remaining time', 24, 74, 234, 406),
        screen_hit(entities, asset_base, 'target_temperature', 'Target temperature', 248, 74, 458, 406),
        screen_hit(entities, asset_base, 'speed_level', 'Speed level', 472, 74, 682, 406),
        screen_hit(entities, asset_base, 'temperature', 'Measured bowl temperature', 706, 80, 994, 376),
        screen_hit(entities, asset_base, 'weight', 'Scale weight', 706, 386, 994, 476),
        screen_hit(entities, asset_base, 'current_recipe', 'Recipe / program context', 24, 420, 526, 508),
        screen_hit(entities, asset_base, 'read_only', 'Read-only status', 532, 472, 668, 500),
        screen_hit(entities, asset_base, 'lid_open', 'Lid status pill', 24, 524, 178, 576),
        screen_hit(entities, asset_base, 'bowl_present', 'Bowl status pill', 192, 524, 346, 576),
        screen_hit(entities, asset_base, 'motor', 'Motor status pill', 360, 524, 514, 576),
        screen_hit(entities, asset_base, 'heater', 'Heater status pill', 528, 524, 682, 576),
    ]

    frame_card = {
        'type': 'picture-elements',
        'image': f'{asset_base}/monsieur-cuisine-connect-frame.svg',
        'elements': frame_elements,
    }

    drawer_border_js = (
        f"[[[ const ro = states['{entities['read_only']}']?.state === 'on'; "
        f"const ph = states['{entities['preheating']}']?.state === 'on'; "
        f"const hasRec = typeof states['{entities['current_recipe']}']?.state === 'string' "
        f"&& !['unknown','unavailable',''].includes(states['{entities['current_recipe']}'].state.toLowerCase()); "
        f"const col = (ro || ph) ? '#FFC14D55' : (hasRec ? '#FF8A3D55' : '#5CC8FF55'); "
        f"return '1.5px solid ' + col; ]]]"
    )

    drawer_card = {
        'type': 'conditional',
        'conditions': [
            {
                'condition': 'or',
                'conditions': [
                    {
                        'condition': 'state',
                        'entity': entities['current_recipe'],
                        'state_not': ['unknown', 'unavailable'],
                    },
                    {
                        'condition': 'state',
                        'entity': entities['waiting_recipe'],
                        'state_not': ['unknown', 'unavailable'],
                    },
                ],
            }
        ],
        'card': {
            'type': 'custom:button-card',
            'entity': entities['current_recipe'],
            'name': 'Monsieur Cuisine Connect Recipe Hero Drawer',
            'show_name': False,
            'show_icon': False,
            'triggers_update': all_entities,
            'tap_action': {'action': 'more-info', 'entity': entities['recipe_image']},
            'hold_action': {'action': 'more-info', 'entity': entities['current_recipe']},
            'styles': {
                'card': [
                    {'background': 'linear-gradient(135deg, #131D2E 0%, #0B1424 100%)'},
                    {'border': drawer_border_js},
                    {'border-radius': '16px'},
                    {'padding': '16px'},
                    {'box-shadow': 'none'},
                ],
                'grid': [{'display': 'block'}],
                'custom_fields': {'hero': [{'width': '100%'}]},
            },
            'custom_fields': {'hero': build_drawer_js(prefix, lang)},
        },
    }

    def action_pill(name: str, entity: str, tap_action: dict, conditions: list[dict],
                    bg: str, fg: str, border: str, symbol: str) -> dict:
        return {
            'type': 'conditional',
            'conditions': [
                {'condition': 'state', 'entity': entities['read_only'], 'state_not': 'on'},
                *conditions,
            ],
            'card': {
                'type': 'custom:button-card',
                'entity': entity,
                'name': f'{symbol} {name}',
                'show_icon': False,
                'tap_action': tap_action,
                'styles': {
                    'card': [
                        {'background': bg},
                        {'color': fg},
                        {'border': f'1.5px solid {border}'},
                        {'border-radius': '12px'},
                        {'padding': '10px 14px'},
                        {'font-size': '13px'},
                        {'font-weight': '700'},
                        {'box-shadow': 'none'},
                    ],
                },
            },
        }

    actions_card = {
        'type': 'conditional',
        'conditions': [
            {'condition': 'state', 'entity': entities['read_only'], 'state_not': 'on'},
            {
                'condition': 'or',
                'conditions': [
                    {'condition': 'state', 'entity': entities['skip_preheat'], 'state_not': 'unavailable'},
                    {'condition': 'state', 'entity': entities['stop_recipe'], 'state_not': 'unavailable'},
                    {
                        'condition': 'and',
                        'conditions': [
                            {'condition': 'state', 'entity': entities['resume'], 'state_not': ''},
                            {'condition': 'state', 'entity': entities['waiting_recipe'], 'state_not': ['unknown', 'unavailable']},
                        ],
                    },
                ],
            },
        ],
        'card': {
            'type': 'horizontal-stack',
            'cards': [
                action_pill(
                    t['btn_skip_long'],
                    entities['skip_preheat'],
                    {
                        'action': 'perform-action',
                        'perform_action': 'button.press',
                        'target': {'entity_id': entities['skip_preheat']},
                    },
                    [{'condition': 'state', 'entity': entities['skip_preheat'], 'state_not': 'unavailable'}],
                    '#FFC14D', '#070E1B', '#FFD980', '»',
                ),
                action_pill(
                    t['btn_stop_recipe_long'],
                    entities['stop_recipe'],
                    {
                        'action': 'perform-action',
                        'perform_action': 'button.press',
                        'target': {'entity_id': entities['stop_recipe']},
                    },
                    [{'condition': 'state', 'entity': entities['stop_recipe'], 'state_not': 'unavailable'}],
                    'rgba(255,90,95,0.18)', '#FF8084', '#FF5A5F', '■',
                ),
                action_pill(
                    t['btn_remove_wait'],
                    entities['waiting_recipe'],
                    {
                        'action': 'perform-action',
                        'perform_action': 'toque_companion.remove_waiting_recipe',
                    },
                    [
                        {'condition': 'state', 'entity': entities['resume'], 'state_not': ''},
                        {'condition': 'state', 'entity': entities['waiting_recipe'], 'state_not': ['unknown', 'unavailable']},
                    ],
                    'rgba(92,200,255,0.16)', '#5CC8FF', '#5CC8FF', '✕',
                ),
            ],
        },
    }

    return {
        'type': 'vertical-stack',
        'cards': [frame_card, drawer_card, actions_card],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description='Generate standalone Toque Companion Lovelace card YAML.')
    parser.add_argument('--prefix', default='monsieur_cuisine_connect_', help='Entity ID prefix after domain (default: monsieur_cuisine_connect_)')
    parser.add_argument('--lang', choices=('en', 'fr'), default='en', help='UI language (default: en)')
    parser.add_argument('--layout', choices=('A', 'B'), default='A', help='Card layout: A (in-screen preview) or B (frame + hero drawer)')
    parser.add_argument('--asset-base', default='/local/toque', help='Home Assistant /local asset base URL (default: /local/toque)')
    parser.add_argument('--out', help='Output YAML file path (prints to stdout if omitted)')
    args = parser.parse_args()

    if args.layout == 'B':
        card = build_layout_b_card(prefix=args.prefix, lang=args.lang, asset_base=args.asset_base)
    else:
        card = build_card(prefix=args.prefix, lang=args.lang, asset_base=args.asset_base)
    header = (
        f"# Toque Companion v0.4.0 — Monsieur Cuisine Connect interactive tile ({args.lang}, Layout {args.layout})\n"
        f"# Entity prefix: {args.prefix} | Assets: {args.asset_base.rstrip('/')}/\n"
        f"# Requires: custom:button-card (HACS) and SVG files under /config/www/toque/\n"
    )
    rendered = header + yaml.safe_dump(card, sort_keys=False, allow_unicode=True, width=120)
    if args.out:
        Path(args.out).write_text(rendered, encoding='utf8')
    else:
        sys.stdout.write(rendered)


if __name__ == '__main__':
    main()
