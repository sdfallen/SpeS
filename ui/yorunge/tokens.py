"""Yörünge tasarım değişkenleri (renk, boşluk, katman, hareket katsayıları).

Kaynak: Fides tasarımı codex/spes-v2-design @ ab5ce2c, design/tokens.css. Değerler kullanıcı
onaylı B2 hareket dilidir; elle değiştirme. Açık tema ``html[data-theme="light"]``.
"""

TOKENS_CSS = r'''
:root {
  --color-night: #071311;
  --color-sheet: #10231f;
  --color-raised: #17302b;
  --color-edge: #34514a;
  --color-ink: #effbf6;
  --color-muted: #acc5be;
  --color-mint: #6bf5c7;
  --color-honey: #ffda87;
  --color-rose: #ffb5ae;
  --color-danger: #502425;
  --color-focus: #fff18b;

  --font-ui: "Segoe UI", Arial, sans-serif;
  --font-code: Consolas, "Courier New", monospace;
  --font-small: 13px;
  --font-body: 15px;
  --font-title: clamp(28px,3.1vw,52px);

  --gap-xs: 4px;
  --gap-sm: 8px;
  --gap-md: 12px;
  --gap-lg: 16px;
  --gap-xl: 24px;
  --gap-xxl: 32px;

  --radius-button: 10px;
  --radius-card: 18px;
  --radius-panel: 22px;

  --shadow-panel: 0 16px 68px #0008;
  --shadow-active: 0 0 32px #42ffad0a;

  --layer-rope: 0;
  --layer-core: 1;
  --layer-card: 2;
  --layer-held: 3;
  --layer-panel: 6;
  --layer-stop: 8;

  --motion-stepHz: 120;
  --motion-mass: 1;
  --motion-homeK: 162;
  --motion-homeD: 14;
  --motion-tetherK: 68;
  --motion-tetherD: 4;
  --motion-pointerK: 1800;
  --motion-pointerD: 72;
  --motion-air: 3.4;
  --motion-throwMax: 3300;
  --motion-dragSlop: 5;
  --motion-warning: 0.68;
  --motion-thresholdMin: 72;
  --motion-thresholdMax: 110;
  --motion-thresholdRatio: 0.078;
  --motion-contactK: 3200;
  --motion-contactD: 45;
  --motion-restitution: 0.52;
  --motion-wall: 0.46;
  --motion-segments: 16;
  --motion-iterations: 7;
  --motion-gravity: 720;
  --motion-retention: 0.963;
  --motion-tipK: 460;
  --motion-tipD: 31;
  --motion-cutK: 285;
  --motion-cutD: 22;
  --motion-panelK: 385;
  --motion-panelD: 30;

  --size-hubMin: 106px;
  --size-hubPreferred: 20vh;
  --size-hubMax: 182px;
  --size-cardMin: 180px;
  --size-cardPreferred: 16vw;
  --size-cardMax: 210px;
  --size-cardHeight: 92px;
  --size-compactWidth: 156px;
  --size-compactHeight: 84px;
  --size-compactHub: 88px;

  --provider-fides: #e1ece8;
  --provider-eos: #86d2ff;
  --provider-fatum: #ffab87;
}

html[data-theme="light"] {
  --color-night: #f2f8f5;
  --color-sheet: #fff;
  --color-ink: #102d26;
  --color-raised: #d5ede4;
  --color-edge: #acc7bd;
  --color-muted: #425e56;
  --color-honey: #744000;
  --color-mint: #006849;
  --color-rose: #942918;
  --color-danger: #fddbd4;
  --color-focus: #782055;
  --provider-fides: #233f38;
  --provider-eos: #064c7c;
  --provider-fatum: #862e16;
}
'''
