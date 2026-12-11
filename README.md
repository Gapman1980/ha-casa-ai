# Casa AI → Home Assistant

![Casa AI for Home Assistant](docs/images/copertina.png)

**[Italiano](#italiano) · [English](#english)**

Un assistente per Home Assistant che risponde a voce e per iscritto e comanda la casa, con le **AI gratuite**. Metti una chiave: il resto si crea da solo.
A voice and chat assistant for Home Assistant that runs your home with **free AI models**. Enter one key: everything else is created automatically.

[![Apri in HACS / Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Gapman1980&repository=ha-casa-ai&category=integration)
[![Aggiungi l'integrazione / Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=casa_ai)

---

## Italiano

### Cosa fa
- 💬 **Chat e voce**: scrivi o parla, la risposta appare mentre viene scritta e viene letta ad alta voce
- 🔑 **Una sola chiave gratuita** (Google Gemini) basta per chat, ascolto e voce
- 🔁 **Cambio automatico**: se un'AI è occupata o ha finito la quota, risponde subito la successiva
- 🏠 **Conosce la tua casa**: luci, tapparelle, clima, consumi, meteo, calendari, liste, storico
- ⚡ **Comandi istantanei**: "accendi la luce della cucina" parte senza AI, anche a quota finita
- 🔒 **Sicura**: cancelli, serrature, garage, allarmi, script e simili **chiedono conferma**. Il controllo è nel programma: l'AI non può saltarlo
- 📜 **Regole tue**: nome, carattere, persone e regole della casa, scritte a parole
- 🎛️ **Dispositivi tuoi**: decidi cosa vede, cosa comanda, cosa è di sola lettura, cosa resta nascosto
- 🧠 **Memoria**: "ricordati che…" e "dimentica…"; i ricordi si leggono e si correggono dalle opzioni
- 🗣️ **Riconosce chi parla** da un tablet condiviso, dalla voce o chiedendolo ([come si fa](#il-tablet-condiviso-e-il-riconoscimento-delle-voci))
- 🌐 **Cerca su internet**: notizie, Wikipedia e meteo di ogni città, senza altre chiavi
- 🪄 **Card e pannello pronti**: si caricano da soli, niente risorse da aggiungere
- 🇮🇹 🇬🇧 In italiano e in inglese

![telefono](docs/images/telefono.png)

| Nella barra laterale | Nella tua dashboard |
|---|---|
| ![pannello](docs/images/pannello.png) | ![dashboard](docs/images/dashboard.png) |

> Le immagini vengono da una **casa di prova** con risposte dimostrative: nessun dato reale.

### Cosa serve
- Home Assistant **2026.12** o più recente
- [HACS](https://hacs.xyz) (consigliato)
- Una **chiave gratuita**: vedi sotto

### 1. Prendi la chiave (un minuto)
1. Apri **[Google AI Studio](https://aistudio.google.com/apikey)** ed entra con un account Google.
2. Premi **Crea chiave API** e copiala.

Facoltative, di riserva: [Groq](https://console.groq.com/keys) e [OpenRouter](https://openrouter.ai/settings/keys). Più chiavi = meno attese.
Preferisci tutto in casa? Usa **Ollama** o un altro server compatibile OpenAI: basta l'indirizzo.

### 2. Installa
**Con HACS**
1. Premi **Apri in HACS** qui sopra (oppure HACS → ⋮ → *Repository personalizzati* → `https://github.com/Gapman1980/ha-casa-ai`, categoria **Integrazione**).
2. Scarica **Casa AI** e **riavvia** Home Assistant.

**A mano**: copia `custom_components/casa_ai` dentro `/config/custom_components/` e riavvia.

### 3. Configura
Premi **Aggiungi l'integrazione** qui sopra (oppure Impostazioni → Dispositivi e servizi → **Aggiungi integrazione** → *Casa AI*). Ti guida in sei passi; solo la chiave è obbligatoria, per il resto puoi premere sempre *Prossimo*.

![configurazione](docs/images/configurazione.png)

| Passo | Cosa chiede |
|---|---|
| **Chiavi** | Una chiave. Viene provata subito: se è sbagliata te lo dice |
| **La tua casa** | Nome dell'assistente, carattere, persone, regole |
| **Dispositivi** | Cosa può vedere e comandare |
| **Voce** | Chi ascolta e chi parla. Vuoto = sceglie da sola |
| **Tablet condiviso** | Solo se hai un tablet usato da tutti: altrimenti vai avanti |
| **Aspetto** | Pannello laterale, comandi istantanei, ricerca su internet, dashboard su cui mettere la card |

**Cosa si crea da solo**: l'assistente vocale in Assist, la voce nella barra laterale, la card, e le entità di ascolto, voce e *AI in uso*. Se togli l'integrazione spariscono anche loro (la card aggiunta alla dashboard si toglie a mano).

### Cambiare idea
Impostazioni → Dispositivi e servizi → **Casa AI** → ⚙️. Per le chiavi: **⋮ → Riconfigura**.

![opzioni](docs/images/opzioni.png)

### Le regole della casa
Si scrivono a parole, una per riga. Esempi:
```
Di notte non accendere le luci oltre il 30%.
Quando dico "buonanotte" spegni tutte le luci e chiudi le tapparelle.
Il consumo della casa è sensor.consumo_casa.
Il giardino è la zona dietro casa, il cortile quella davanti.
Con Leo, che ha 6 anni, usa parole semplici.
```
Le regole orientano l'AI. Per i **divieti veri** usa la pagina *Dispositivi*, che invece è vincolante.

### Dispositivi e conferme
| Scelta | Effetto |
|---|---|
| **Esposte ad Assist** | Vede le entità già scelte in Impostazioni → Assistenti vocali → Esponi |
| **Tutta la casa** | Vede tutto tranne le entità nascoste, diagnostiche e di configurazione |
| **Scelgo io** | Solo le stanze e le entità indicate |
| **Nascondi** | L'AI non sa che esistono |
| **Solo lettura** | Può dirne lo stato, non comandarle |
| **Chiedi sempre conferma** | In più rispetto a quelle protette da sole |
| **Non chiedere conferma** | Per uno script o un pulsante innocuo |

Protetti da soli: serrature, allarmi, valvole, sirene, script, pulsanti, cancelli e garage, e ciò che nel nome contiene parole come *cancello, portone, forno, caldaia, frigo, router, pompa*. Telecamere, posizioni GPS, automazioni e aggiornamenti non vengono **mai** mostrati. Disinserire l'allarme non è possibile. Ogni comando vale con i permessi dell'utente che lo chiede.

> La protezione per nome è un aiuto, non una garanzia: controlla la pagina *Dispositivi* se hai apparecchi delicati con nomi insoliti.

### Il tablet condiviso e il riconoscimento delle voci
Hai un **tablet a muro** che usano tutti? Di solito l'assistente non sa con chi parla. Casa AI sì.

| Chiede chi sei | Registra le voci |
|---|---|
| ![chi sei](docs/images/tablet_chi.png) | ![voci](docs/images/tablet_voci.png) |

**1. Senza installare altro: lo chiede.** Dai al tablet un suo utente di Home Assistant (per esempio *Tablet*, non amministratore). Poi **Casa AI → ⚙️ → Tablet condiviso e voci** e selezionalo. Da quel momento, su quel tablet:
- la chat chiede **con chi sta parlando**: si tocca il nome o lo si dice
- quando cambia persona riparte una conversazione nuova, così nessuno legge quella di un altro
- dopo 5 minuti senza usarla dimentica chi c'era e cancella la chat

I nomi sono quelli scritti in *Chi vive in casa*.

**2. Con l'add-on Voci: vi riconosce dalla voce.** È facoltativo e serve Home Assistant OS o Supervised.

[![Aggiungi il repository / Add repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FGapman1980%2Fha-casa-ai)

1. Premi il pulsante qui sopra (oppure Impostazioni → App → Store delle app → ⋮ → *Repository* → `https://github.com/Gapman1980/ha-casa-ai`).
2. Installa **Casa AI - Voices**, attiva *Avvia all'avvio* e avvialo. La prima volta ci mette qualche minuto. Casa AI lo **trova da sola**.
3. Sul tablet ricarica la pagina, apri la chat e tocca **Voci**. Ognuno preme *Registra* e legge per **20 secondi** il testo sullo schermo.

Se non è sicura, chiede. Le voci restano **in casa**: si salvano solo come numeri (l'impronta), mai come audio.

> Il riconoscimento **non è una serratura**: serve a rispondere alla persona giusta e non dà nessun permesso in più. Può sbagliare con voci simili, bambini piccoli o molto rumore. Le voci si registrano solo dal tablet condiviso o da un amministratore, e serve **https** per il microfono.

### La card
Dashboard → ✏️ → **Aggiungi card** → **Casa AI**.
```yaml
type: custom:casa-ai-card
mode: mini        # mini = tessera che apre la chat | full = chat intera
name: Nuvola      # facoltativo
height: 560       # facoltativo, solo con mode: full
demo: false       # true = dimostrazione
```

### Nelle automazioni
Altri esempi in [`examples/automazioni.yaml`](examples/automazioni.yaml).
```yaml
actions:
  - action: conversation.process
    data:
      agent_id: conversation.casa_ai
      text: "Riassumi in due frasi com'è la casa adesso"
    response_variable: risposta
  - action: notify.mobile_app_telefono
    data:
      message: "{{ risposta.response.speech.plain.speech }}"
```

### Privacy, da sapere
- Le chiavi restano nel tuo Home Assistant e vanno solo al rispettivo fornitore.
- A ogni domanda, **nomi e stati delle entità permesse, le tue regole, le persone, la memoria e la frase detta** vengono mandati all'AI scelta. Con l'ascolto o la voce Gemini, anche l'audio e il testo da leggere.
- Se cerca su internet, le parole cercate vanno a Google News, Wikipedia o Open-Meteo. Si spegne da *Aspetto*.
- Le impronte delle voci non escono mai di casa.
- I **piani gratuiti** possono usare questi dati per migliorare i loro servizi: leggi le condizioni del fornitore. Se non ti va, usa **Ollama** in casa.

### Domande frequenti
- **Il microfono non va.** I browser lo permettono solo con **https** (per esempio Home Assistant Cloud). Nell'app, con l'indirizzo locale `http`, si apre al suo posto l'assistente dell'app.
- **"Le AI gratuite sono occupate".** Hai finito la quota del minuto o del giorno. Aggiungi una seconda chiave: i modelli di riserva hanno quote separate.
- **La voce cambia.** La quota della voce Gemini è piccola: quando finisce parla il telefono. Con Home Assistant Cloud o Piper non succede.
- **Non vede un dispositivo.** Controlla *Dispositivi* nelle opzioni, oppure Impostazioni → Assistenti vocali → Esponi.
- **Sul tablet non vedo il pulsante Voci.** L'add-on deve essere avviato e l'utente del tablet selezionato nelle opzioni. Poi ricarica la pagina.
- **Non mi riconosce.** Ripeti la registrazione: ogni volta migliora. Oppure abbassa `threshold` nella configurazione dell'add-on.
- **Non voglio la voce nella barra laterale.** Opzioni → Aspetto.
- **Quale AI sta rispondendo?** Guarda il sensore *AI in uso*: elenca anche tutta la catena.

### Limiti
Le AI possono sbagliare: non usarla per cose di sicurezza. La velocità dipende dal fornitore. La ricerca su internet legge titoli di notizie e Wikipedia, non i siti interi. Progetto indipendente, non legato a Google, Groq, OpenRouter o Home Assistant.

### Problemi o idee?
Apri una [issue](https://github.com/Gapman1980/ha-casa-ai/issues/new/choose) e allega la **diagnostica** (Casa AI → ⋮ → *Scarica diagnostica*): non contiene chiavi, regole né ricordi. **Non pubblicare mai le chiavi.**

---

## English

### Features
- 💬 **Chat and voice**: write or talk, the answer appears while it is written and is read aloud
- 🔑 **One free key** (Google Gemini) is enough for chat, listening and speaking
- 🔁 **Automatic switching**: when an AI is busy or out of quota, the next one answers
- 🏠 **Knows your home**: lights, covers, climate, energy, weather, calendars, lists, history
- ⚡ **Instant commands**: "turn on the kitchen light" runs without AI, even with no quota left
- 🔒 **Safe**: gates, locks, garage doors, alarms, scripts and the like **ask for confirmation**. Enforced by code: the AI cannot skip it
- 📜 **Your rules**: name, character, people and house rules, in plain words
- 🎛️ **Your devices**: choose what it sees, operates, only reads, or never knows about
- 🧠 **Memory**: "remember that…" and "forget…"
- 🗣️ **Knows who is talking** on a shared tablet, by voice or by asking
- 🌐 **Internet search**: news, Wikipedia and weather of any town, no extra key
- 🪄 **Card and sidebar panel included**: no resources to add

![english](docs/images/english.png)

### Installation
Requires Home Assistant **2026.12** or newer.
1. Get a free key from **[Google AI Studio](https://aistudio.google.com/apikey)**. Optional backups: [Groq](https://console.groq.com/keys), [OpenRouter](https://openrouter.ai/settings/keys). Or use your own **Ollama** / OpenAI compatible server.
2. Click **Open in HACS** above (or HACS → ⋮ → *Custom repositories* → `https://github.com/Gapman1980/ha-casa-ai`, type **Integration**), download **Casa AI** and **restart**.
3. Click **Add integration** above. Six guided steps; only the key is mandatory.

The Assist voice assistant, sidebar panel, card and entities are created automatically. Change anything later from **Casa AI → ⚙️**; for the keys use **⋮ → Reconfigure**.

### Devices and confirmations
Choose between *exposed to Assist*, *whole house* or *I choose*; then hide entities, make them read only, or always/never ask for confirmation. Protected by default: locks, alarms, valves, sirens, scripts, buttons, gates, garage doors, and names containing words such as *oven, boiler, fridge, router, pump*. Cameras, GPS positions, automations and updates are **never** shown. The alarm cannot be disarmed. Commands run with the permissions of the user who asks. Name matching is a help, not a guarantee: check the page if you own delicate devices with unusual names.

### Shared tablet and voice recognition
For a wall tablet used by everybody. Give it its own Home Assistant user, then select it in **Casa AI → ⚙️ → Shared tablet and voices**: the chat asks **who is talking**, starts a new conversation when the person changes, and forgets everything after 5 idle minutes.

Optionally, the **Casa AI - Voices** add-on recognises people **by voice** (Home Assistant OS or Supervised):

[![Aggiungi il repository / Add repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FGapman1980%2Fha-casa-ai)

Add the repository, install and start *Casa AI - Voices* (Casa AI finds it by itself), reload the page on the tablet, tap **Voices**, and everyone reads a text aloud for 20 seconds. Voices stay at home, stored only as numbers, never as audio. It **is not a lock**: it gives no extra permission and it can be wrong.

### Card
```yaml
type: custom:casa-ai-card
mode: mini        # mini = tile opening the chat | full = whole chat
name: Nuvola      # optional
height: 560       # optional, only with mode: full
```

### Privacy
Keys stay in your Home Assistant and are sent only to their provider. At every question the **names and states of the allowed entities, your rules, people, memory and what you said** are sent to the AI you chose; with Gemini voice, audio too. Internet searches go to Google News, Wikipedia or Open-Meteo (can be turned off). Voice prints never leave your home. **Free plans** may use this data to improve their services: read their terms, or run **Ollama** at home.

### FAQ
- **Microphone not working**: browsers only allow it over **https** (e.g. Home Assistant Cloud).
- **"All the AI models are busy"**: quota finished. Add a second key.
- **The voice changes**: the free Gemini voice quota is small; when it ends your device speaks. Home Assistant Cloud or Piper avoid this.

AI can be wrong: do not rely on it for safety. Internet search reads news titles and Wikipedia, not whole sites. Independent project, not affiliated with Google, Groq, OpenRouter or Home Assistant.

---
MIT License · © 2026 Gapman1980
