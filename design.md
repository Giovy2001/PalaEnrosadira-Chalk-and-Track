# The Vertical Tactical — Design System

> Versione riconciliata: il blocco token è la fonte numerica di verità. Le regole
> narrative definiscono comportamento, gerarchia e tono. Ogni hex storico citato
> nella prosa è stato sostituito dal corrispondente token.

## 1. North Star: The Kinetic Ascent

L'interfaccia deve sembrare una palestra di arrampicata: strutturata, tattile e
pronta all'azione. Si usano **asimmetria intenzionale**, **profondità tonale** e
l'arancio di sicurezza per guidare l'occhio. Niente superfici piatte o template
generici: ogni blocco è uno strato di roccia.

## 2. Token

### Colori

| Gruppo | Token | Valore |
|---|---|---|
| Superfici | `surface` / `surface-dim` / `background` | `#0c0e10` |
| Superfici | `surface-container-lowest` | `#000000` |
| Superfici | `surface-container-low` | `#111416` |
| Superfici | `surface-container` | `#171a1c` |
| Superfici | `surface-container-high` | `#1d2022` |
| Superfici | `surface-container-highest` / `surface-variant` | `#232629` |
| Superfici | `surface-bright` | `#292c2f` |
| Testo | `on-surface` / `on-background` | `#eeeef0` |
| Testo | `on-surface-variant` | `#aaabad` |
| Primario | `primary` / `surface-tint` | `#ff9155` |
| Primario | `primary-dim` | `#fb7826` |
| Primario | `on-primary` | `#521f00` |
| Primario | `primary-container` | `#fe7b29` |
| Primario | `on-primary-container` | `#3f1600` |
| Secondario | `secondary` | `#9193ff` |
| Secondario | `secondary-dim` | `#6060f7` |
| Secondario | `on-secondary` | `#0c0079` |
| Secondario | `secondary-container` | `#2e27c8` |
| Secondario | `on-secondary-container` | `#ccccff` |
| Terziario | `tertiary` | `#fff8f6` |
| Terziario | `tertiary-dim` | `#efd8cd` |
| Terziario | `on-tertiary` | `#6c5b53` |
| Terziario | `tertiary-container` | `#fee6db` |
| Errore | `error` | `#ff716c` |
| Errore | `error-dim` | `#d7383b` |
| Errore | `on-error` | `#490006` |
| Errore | `error-container` | `#9f0519` |
| Errore | `on-error-container` | `#ffa8a3` |

Sono inoltre definiti i token `*-fixed` / `*-fixed-dim` / `on-*-fixed` e i colori
utente `--user-color-1..8`, ricalibrati sulla stessa famiglia cromatica.

### Regole colore

- **No-Line**: vietati bordi 1px per separare sezioni. La separazione avviene con
  cambi di superficie (`surface` → `surface-container-low` → `surface-container-high`).
- L'unica eccezione è il **ghost border** al 15% di `outline-variant`, usato solo
  nello stato di focus.
- Elementi flottanti: `surface_variant` al 60% + `backdrop-filter: blur(20px)`.
- Bottoni primari: gradiente `primary-dim → primary`, come alluminio anodizzato.
- Link: sempre `primary`, mai blu standard.
- Successo: `secondary-fixed` / `on-secondary-fixed`.

### Tipografia

Font unico: **Arimo** (400/700, anche italic).

| Token | Dimensione | Peso | Interlinea | Uso |
|---|---|---|---|---|
| `display-lg` | 3.5rem | 700 | 1.1 | Statistiche e nomi via |
| `headline-md` | 1.75rem | 700 | 1.2 | Titoli di sezione |
| `body-lg` | 1rem | 400 | 1.5 | Testo principale |
| `body-md` | 0.875rem | 400 | 1.4 | Testo secondario |
| `label-md` | 0.75rem | 700 | 1.2 | Metadati in maiuscolo |

### Raggi, spaziature, profondità

- Raggi: `sm .25rem`, `DEFAULT .5rem`, `md .75rem`, `lg 1rem`, `xl 1.5rem`, `full 9999px`.
- Spaziature: `.25 / .5 / .75 / .9 / 1 / 1.5 / 2 / 2.5 / 3 / 5.5rem`.
- Skip tra elementi di una lista "Rack": `.9rem`.
- Hero padding: `5.5rem`.
- Lift: sovrapposizione di superfici, ombra calda con blur 24px e 6% di
  `on-primary-fixed-variant`. Niente ombre grigie.
- Grain: 2% di opacity sui container, come gesso su presa.

## 3. Componenti

- **Bottoni — The Gear Set**: `primary` per azioni critical path, `secondary` per
  progresso positivo, `ghost` per navigazione/annulla, `danger` per eliminazione.
- **Card — The Rack**: sfondo `surface-container-low`, hover a
  `surface-container-high`, nessun bordo, titolo sovrapposto alla foto con scrim.
- **Input tattili**: sfondo `surface-container-highest`, focus a `surface-bright`
  con ghost border secondario. Checkbox/radio usano `secondary`.
- **Chip Beta**: `label-md` con `primary-container` / `on-primary-container`.
- **Highlighter prese**: anelli semitrasparenti; colore semantico:
  start `primary`, middle `secondary`, zone `tertiary`, top `error`.
- **Grade badge**: contenitore asimmetrico in `surface-bright`, stile glass.

## 4. Accessibilità e motion

- Contrasto sempre con la coppia `on-*` del colore di sfondo.
- `:focus-visible` con anello secondario a 3px di offset.
- Target touch minimo 44px.
- Transizioni 150–200ms, disattivate con `prefers-reduced-motion`.
- Selezione testo sempre consentita, tranne nel drag delle prese.
