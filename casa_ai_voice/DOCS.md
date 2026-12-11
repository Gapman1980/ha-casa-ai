# Casa AI - Voices

**Italiano** · Facoltativo. Serve all'integrazione **Casa AI** per riconoscere dalla voce chi parla a un tablet condiviso.

1. Installa e avvia questo add-on (la prima volta ci mette qualche minuto) e attiva *Avvia all'avvio*.
2. In **Casa AI → ⚙️ → Tablet condiviso** scegli l'utente del tablet.
3. Sul tablet apri la chat, tocca **Voci** e ognuno registra la sua voce per 20 secondi.

Non c'è altro da configurare: l'integrazione lo trova da sola. Le voci restano in casa e si salvano solo come numeri (l'impronta), mai come audio.
Riconoscere una voce **non è una serratura**: serve per rispondere alla persona giusta e non dà nessun permesso in più.

- `threshold`: quanto deve somigliare la voce. Più alto = sbaglia meno ma riconosce meno.
- `margin`: quanto deve staccare la seconda persona più simile.

---

**English** · Optional. Lets the **Casa AI** integration recognise who is talking to a shared tablet.

1. Install and start this add-on (the first time takes a few minutes) and enable *Start on boot*.
2. In **Casa AI → ⚙️ → Shared tablet** choose the user of the tablet.
3. On the tablet open the chat, tap **Voices**, and everyone records their voice for 20 seconds.

Nothing else to set: the integration finds it. Voices stay at home, stored only as numbers (a voice print), never as audio.
Recognising a voice **is not a lock**: it only helps to answer the right person and gives no extra permission.

Credits: [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) (Apache 2.0), [WeSpeaker](https://github.com/wenet-e2e/wespeaker) ResNet34 model trained on VoxCeleb (CC BY 4.0).
