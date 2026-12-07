================================================================================
FPL AdminBot - Assistant Administratif Intelligent Multilingue (FR / AR / EN)
================================================================================
Etablissement : Universite Abdelmalek Essaadi - Faculte Polydisciplinaire de Larache (FPL)
Module        : Mini-Projet IA / Systeme RAG
Groupe        : Groupe 5
Etudiant      : KHAZANI ILIAS (Code Apogee / Etudiant : SMI 0148/24)
Technologies  : Python, Flask, Lingua, Sentence-Transformers, ChromaDB, PyPDF, Google Gemini API

--------------------------------------------------------------------------------
1. PRESENTATION DU PROJET
--------------------------------------------------------------------------------
FPL AdminBot est un chatbot administratif multilingue capable de comprendre et
de repondre aux questions des etudiants de la FPL en Francais (FR), en Arabe
(AR, avec support natif RTL) et en Anglais (EN).

Le systeme detecte automatiquement la langue de l'utilisateur et s'appuie sur
une architecture RAG (Retrieval-Augmented Generation) ancree exclusivement dans
les documents administratifs officiels de la faculte, avec citation cliquable
des sources (nom du fichier PDF et numero de page exact).

--------------------------------------------------------------------------------
2. PIPELINE DE TRAITEMENT DES DONNEES (DATA PIPELINE)
--------------------------------------------------------------------------------
1) Structuration du corpus (generate_fpl_data.py & data/*.pdf) :
   - 9 documents PDF administratifs officiels (3 FR, 3 AR, 3 EN) couvrant :
     inscriptions, attestations de scolarite, examens, compensation, rattrapage,
     bourse Minhaty, AMO et stages PFE.
   - Fichier corpus_manifest.json definissant la verite terrain pour l'evaluation.

2) Extraction et decoupage (rag_engine.py) :
   - Extraction du texte page par page via PyPDF et normalisation des espaces.
   - Decoupage (chunking) en segments de 600 caracteres avec chevauchement
     (overlap) de 12 mots pour preserver le contexte (60 segments indexes).

3) Vectorisation et stockage vectoriel (ChromaDB) :
   - Encodage semantique multilingue via "paraphrase-multilingual-MiniLM-L12-v2"
     (vecteurs denses de dimension 384 normalises L2).
   - Stockage persistant dans chroma_db/ avec metrique de distance cosinus.

4) Recherche cross-lingue et filtrage anti-hallucination :
   - Recherche des Top-K segments pertinents avec priorite linguistique
     (bonus de -0.07 pour les documents dans la langue detectee).
   - Seuil de pertinence stricte (MAX_DISTANCE = 0.62) permettant de rejeter
     100 % des questions hors-sujet.

5) Generation ancree et resiliente (llm_client.py) :
   - Appel a l'API Google GenAI (modele principal : gemini-2.5-flash, modele de
     repli : gemini-2.5-flash-lite) avec memoire conversationnelle de session,
     cache LRU et repli extractif en cas d'indisponibilite reseau.

--------------------------------------------------------------------------------
3. STRUCTURE DU DEPOT GITHUB
--------------------------------------------------------------------------------
Chatbot-FPL-RAG/
|-- app.py                  # Serveur web Flask et routes API (/chat, /reindex, /documents)
|-- rag_engine.py           # Ingestion PDF, chunking, embeddings et recherche ChromaDB
|-- llm_client.py           # Client Gemini API, gestion du contexte, cache et repli
|-- lang_detector.py        # Detection automatique de langue (FR / AR / EN)
|-- generate_fpl_data.py    # Script de generation du corpus PDF multilingue
|-- evaluate_rag.py         # Benchmark quantitatif du pipeline RAG
|-- corpus_manifest.json    # Verite terrain pour le script d'evaluation
|-- requirements.txt        # Dependances Python
|-- .env.example            # Modele de configuration des variables d'environnement
|-- readme.txt              # Guide de deploiement du projet
|-- data/                   # Corpus des 9 documents PDF administratifs de la FPL
|-- templates/
|   `-- index.html          # Interface web multilingue (FR / AR / EN, support RTL)
`-- static/
    |-- style.css           # Charte graphique claire aux couleurs de la FPL
    |-- script.js           # Logique frontend, citations PDF, bascule RTL/LTR
    `-- logo_fpl.png        # Logo officiel de la Faculte Polydisciplinaire de Larache

--------------------------------------------------------------------------------
4. PREREQUIS
--------------------------------------------------------------------------------
- Python 3.10 ou superieur (teste sous Python 3.11 / 3.14)
- Une cle API Google Gemini valide (https://aistudio.google.com/apikey)
- Connexion Internet (telechargement initial du modele d'embeddings et appels API)

--------------------------------------------------------------------------------
5. INSTRUCTIONS DE DEPLOIEMENT ET D'EXECUTION
--------------------------------------------------------------------------------
Etape 1 : Cloner le depot GitHub
    git clone https://github.com/ilyaskhazani2005/Chatbot-FPL-RAG.git
    cd Chatbot-FPL-RAG

Etape 2 : Creer et activer l'environnement virtuel Python
  - Sous Windows (PowerShell) :
    python -m venv venv
    .\venv\Scripts\Activate.ps1

  - Sous Linux / macOS :
    python3 -m venv venv
    source venv/bin/activate

Etape 3 : Installer les dependances
    pip install -r requirements.txt

Etape 4 : Configurer les variables d'environnement
  - Copier le fichier .env.example vers .env :
    cp .env.example .env        (ou sous Windows : copy .env.example .env)
  - Ouvrir .env et renseigner votre cle API Gemini :
    GEMINI_API_KEY=votre_cle_api_gemini
    PORT=5050

Etape 5 : (Optionnel) Regenerer les PDFs et evaluer le moteur RAG
    python generate_fpl_data.py
    python evaluate_rag.py

Etape 6 : Lancer l'application web
    python app.py

Etape 7 : Acceder a l'interface dans le navigateur
    Ouvrir l'URL : http://127.0.0.1:5050
    (Note : au premier lancement, l'indexation des 9 PDFs dans ChromaDB
    s'effectue automatiquement.)
================================================================================