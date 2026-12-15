# FPL AdminBot — Assistant Administratif Intelligent Multilingue (FR / AR / EN)

**Chatbot administratif basé sur une architecture RAG (Retrieval-Augmented Generation)** conçu pour accompagner les étudiants de la **Faculté Polydisciplinaire de Larache (FPL)** — Université Abdelmalek Essaadi.

| Rubrique | Informations |
| :--- | :--- |
| **Établissement** | Université Abdelmalek Essaadi — Faculté Polydisciplinaire de Larache (FPL) |
| **Module** | Mini-Projet IA / Système RAG |
| **Groupe** | Groupe 5 |
| **Réalisé par** | **KHAZANI ILIAS** (Code Étudiant / Apogée : `SMI 0148/24`) |
| **Technologies** | Python, Flask, Lingua, Sentence-Transformers, ChromaDB, PyPDF, Google Gemini API |
| **Dépôt GitHub** | [github.com/ilyaskhazani2005/Chatbot-FPL-RAG](https://github.com/ilyaskhazani2005/Chatbot-FPL-RAG) |

---

## 1. Présentation du Projet

**FPL AdminBot** est un assistant conversationnel intelligent capable de comprendre et de répondre avec précision aux questions administratives et pédagogiques des étudiants de la FPL en **Français (FR)**, en **Arabe (AR, avec support natif RTL)** et en **Anglais (EN)**.

Contrairement aux modèles de langage génériques sujets aux hallucinations, le système s'appuie **exclusivement sur les documents administratifs officiels de la faculté** et affiche systématiquement sous chaque réponse les **sources PDF cliquables** (nom exact du fichier et numéro de page).

### Fonctionnalités principales
* **Multilinguisme natif & Détection automatique :** Identification automatique de la langue via `Lingua` couplée à un sélecteur manuel (`Auto | FR | AR | EN`) et bascule dynamique **RTL / LTR** pour l'arabe.
* **Ancrage strict & Citations vérifiables :** Chaque réponse renvoie vers la page exacte du document officiel (`/documents/<fichier>#page=<page>`). Si l'information est absente du corpus, l'assistant le signale clairement et oriente l'étudiant vers le service de la scolarité.
* **Mémoire conversationnelle de session :** Gestion de sessions isolées (`SessionMemory` avec expiration TTL de 30 minutes) et détection contextuelle des questions de suivi.
* **Haute disponibilité & Résilience :** Exécution avec bascule automatique entre modèles (`gemini-2.5-flash` → `gemini-2.5-flash-lite`), cache LRU avec TTL, et réponses instantanées pour les salutations sans consommer de quota API.
* **Interface Web Institutionnelle :** Charte graphique claire et épurée harmonisée avec l'identité visuelle de la FPL Larache (blanc dominant, bleu académique `#0D2B52`, accents dorés `#C69738`), responsive mobile et bureau.

---

## 2. Architecture Technique & Pipeline RAG

```text
Question Étudiant (FR / AR / EN)
        │
        ▼
[1. Détection de langue (Lingua)] ──► Mode Auto ou Forcé (FR / AR / EN)
        │
        ▼
[2. Vectorisation Multilingue]   ──► paraphrase-multilingual-MiniLM-L12-v2 (384d)
        │
        ▼
[3. Recherche Vectorielle]       ──► ChromaDB (Cosinus, Top-K=4, bonus langue)
        │
        ▼
[4. Filtrage Anti-Hallucination] ──► Seuils stricts (MAX_DISTANCE=0.62, MARGIN=0.10)
        │
        ▼
[5. Génération LLM Résiliente]   ──► Google Gemini 2.5 Flash (Repli : 2.5 Flash-Lite)
        │
        ▼
Réponse structurée (Markdown) + Citations PDF cliquables (Fichier + Page)
```

### Pipeline de traitement des données (`Data & RAG Pipeline`)

1. **Structuration du corpus (`generate_fpl_data.py` & `data/*.pdf`) :**
   * Constitution de **9 documents PDF administratifs officiels** (3 FR, 3 AR, 3 EN) couvrant : inscriptions, attestations de scolarité, relevés de notes, examens, compensation, rattrapage, bourse Minhaty, AMO, transferts et stages PFE.
   * Fichier `corpus_manifest.json` définissant la vérité terrain et les métadonnées pour l'évaluation automatisée.
2. **Extraction et découpage (`rag_engine.py`) :**
   * Extraction du texte page par page via `PyPDF` et normalisation des espaces.
   * Découpage (*chunking*) en segments de **600 caractères** avec chevauchement (*overlap*) de **12 mots** pour préserver la continuité sémantique (**60 segments indexés**).
3. **Vectorisation et base vectorielle (`ChromaDB`) :**
   * Encodage sémantique multilingue via le modèle `paraphrase-multilingual-MiniLM-L12-v2` (vecteurs denses de dimension **384** normalisés L2).
   * Stockage persistant dans `chroma_db/` avec métrique de distance cosinus.
4. **Recherche cross-lingue et filtrage anti-hallucination :**
   * Extraction d'un pool de 12 candidats puis sélection des **Top-K = 4** segments les plus pertinents avec priorité linguistique (`LANG_BONUS = 0.07` pour la langue détectée).
   * Application de seuils stricts (`MAX_DISTANCE = 0.62` et `DISTANCE_MARGIN = 0.10`) permettant de rejeter **100 % des questions hors-sujet**.
5. **Génération ancrée et résiliente (`llm_client.py`) :**
   * Appel à l'API Google GenAI (`gemini-2.5-flash` en principal, `gemini-2.5-flash-lite` en repli avec exécution *hedged* à `4.5s`), température basse (`0.15`), mémoire de session et cache LRU (`300` entrées, TTL `3600s`).

---

## 3. Sécurité & Robustesse

* **Protection contre l'injection de prompt :** Nettoyage systématique des balises structurelles (`<contexte>`, `<historique>`, `<question>`) dans les entrées utilisateur avant construction du prompt LLM.
* **Protection contre le Path Traversal :** Validation stricte des chemins de fichiers lors de la consultation des PDF via `/documents/<filename>`.
* **Contrôle d'accès administrateur :** L'endpoint `POST /reindex` est restreint aux requêtes locales (`127.0.0.1` / `::1`) ou protégé par jeton d'authentification (`ADMIN_TOKEN`).
* **Validation des entrées & Sessions sécurisées :** Limitation de taille des requêtes (`1500` caractères max) et cookies de session configurés avec `HttpOnly` et `SameSite=Lax`.

---

## 4. Corpus Documentaire Officiel (9 PDF · 60 Segments)

| Fichier PDF | Langue | Thématiques couvertes |
| :--- | :---: | :--- |
| `01_FR_Inscription_Stage_Transfert_FPL.pdf` | FR | Inscription administrative, réinscription, convention de stage PFE, transfert |
| `02_FR_Attestations_Examens_FPL.pdf` | FR | Attestation de scolarité, relevés de notes, validation, compensation, rattrapage |
| `03_FR_Bourse_AMO_Contacts_FPL.pdf` | FR | Bourse Minhaty, assurance maladie AMO, contacts des services |
| `04_AR_Inscription_Attestations_FPL.pdf` | AR | وثائق التسجيل، شهادة التسجيل، كشف النقط |
| `05_AR_Examens_Transfert_FPL.pdf` | AR | الامتحانات، دورة الاستدراك، تبرير الغياب، الانتقال |
| `06_AR_Bourse_AMO_Stage_FPL.pdf` | AR | منحة Minhaty، التغطية الصحية AMO، اتفاقية التدريب |
| `07_EN_Enrollment_Certificates_FPL.pdf` | EN | Student enrollment, registration deadlines, academic certificates |
| `08_EN_Exams_Internship_FPL.pdf` | EN | Module validation rules, resit session (rattrapage), internship agreements |
| `09_EN_Scholarship_AMO_Transfer_Contacts_FPL.pdf` | EN | Minhaty scholarship complaints, student health insurance, registrar contacts |

---

## 5. Structure du Dépôt GitHub

```text
Chatbot-FPL-RAG/
├── app.py                  # Serveur web Flask, routes API (/chat, /reindex, /documents) et sécurité
├── rag_engine.py           # Ingestion PDF, chunking, embeddings multilingues et recherche ChromaDB
├── llm_client.py           # Client Gemini API, gestion du contexte, cache LRU et repli multi-modèles
├── lang_detector.py        # Détection automatique de langue (FR / AR / EN)
├── generate_fpl_data.py    # Script de génération du corpus PDF multilingue
├── evaluate_rag.py         # Suite d'évaluation quantitative du pipeline RAG
├── corpus_manifest.json    # Vérité terrain pour le script d'évaluation
├── requirements.txt        # Dépendances Python du projet
├── .env.example            # Modèle de configuration des variables d'environnement
├── README.md               # Documentation technique et guide de déploiement
├── data/                   # Corpus des 9 documents PDF officiels de la FPL
├── docs_visual/            # Version visuelle des documents PDF consultables
├── templates/
│   └── index.html          # Interface web multilingue (FR / AR / EN, support RTL)
└── static/
    ├── style.css           # Charte graphique claire aux couleurs de la FPL Larache
    ├── script.js           # Logique frontend, rendu Markdown, citations PDF et bascule RTL/LTR
    └── logo_fpl.png        # Logo officiel de la Faculté Polydisciplinaire de Larache
```

---

## 6. Installation et Exécution Locale

### Prérequis
* **Python 3.10+** (testé sous Python 3.11 / 3.14)
* Une clé API **Google Gemini** valide ([Google AI Studio](https://aistudio.google.com/apikey))
* Connexion Internet (téléchargement initial du modèle d'embeddings et appels API)

### Étapes de déploiement

1. **Cloner le dépôt GitHub :**
   ```bash
   git clone [https://github.com/ilyaskhazani2005/Chatbot-FPL-RAG.git](https://github.com/ilyaskhazani2005/Chatbot-FPL-RAG.git)
   cd Chatbot-FPL-RAG
   ```

2. **Créer et activer l'environnement virtuel Python :**
   * **Sous Windows (PowerShell) :**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   * **Sous Linux / macOS :**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Installer les dépendances :**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configurer les variables d'environnement :**
   Copier `.env.example` vers `.env` et renseigner votre clé API Gemini :
   ```env
   GEMINI_API_KEY=votre_cle_api_gemini
   GEMINI_MODEL=gemini-2.5-flash
   GEMINI_FALLBACK_MODEL=gemini-2.5-flash-lite
   PORT=5050
   ```

5. *(Optionnel)* **Régénérer les PDF et exécuter le benchmark RAG :**
   ```bash
   python generate_fpl_data.py
   python evaluate_rag.py
   ```

6. **Lancer l'application web :**
   ```bash
   python app.py
   ```
   Ouvrir ensuite l'adresse **`http://127.0.0.1:5050`** dans le navigateur *(au premier lancement, l'indexation des 9 PDF dans ChromaDB s'effectue automatiquement)*.

---

## 7. Endpoints API & Évaluation

| Méthode | Route | Description |
| :---: | :--- | :--- |
| `GET` | `/` | Interface web principale |
| `POST` | `/chat` | Traite une question (`{"message": "...", "lang": "AUTO\|FR\|AR\|EN"}`) et renvoie la réponse + sources PDF |
| `POST` | `/clear` | Réinitialise la mémoire conversationnelle de la session |
| `POST` | `/reindex` | Reconstruit l'index ChromaDB (restreint à `localhost` ou protégé par `ADMIN_TOKEN`) |
| `GET` | `/documents/<fichier>` | Ouvre le document PDF officiel directement à la page citée |
| `GET` | `/health` | Vérifie l'état du serveur, le nombre de PDF et de segments indexés |

### Résultats du benchmark (`evaluate_rag.py`)
* **Taux de réussite global :** **9 / 9 scénarios validés (100 %)** sur les requêtes FR, AR, EN et le rejet des questions hors-sujet.
* **Précision des citations :** Identification exacte du document source et du numéro de page pour chaque réponse générée.
