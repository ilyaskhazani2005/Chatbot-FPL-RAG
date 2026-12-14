/* FPL AdminBot — interface FR / AR / EN avec mode de langue et RTL */
(function () {
  "use strict";

  var ARABIC_RE = /[؀-ۿݐ-ݿࢠ-ࣿ]/g;
  var LATIN_RE = /[A-Za-zÀ-ÿ]/g;
  var LANGS = ["FR", "AR", "EN"];
  var MAX_CHARS = 1500;
  var TIMEOUT_MS = 45000;

  var I18N = {
    FR: {
      university: "Université Abdelmalek Essaadi", faculty: "Faculté Polydisciplinaire de Larache",
      suggestions: "Questions rapides", suggestLang: "Langue des suggestions",
      pdfs: "PDF", segments: "Segments", reindex: "Réindexer les PDF", newChat: "Nouvelle conversation",
      title: "Assistant Administratif FPL", online: "En ligne", offline: "Hors ligne", checking: "Connexion…",
      answerLang: "Langue des réponses", menu: "Ouvrir le menu", close: "Fermer le menu",
      navigation: "Navigation", conversation: "Conversation",
      welcomeTitle: "Comment pouvons-nous vous aider ?",
      welcomeText: "Inscription, attestations, relevés de notes, rattrapage, bourse Minhaty, stage PFE : posez votre question en français, en arabe ou en anglais.",
      disclaimer: "Les réponses proviennent des documents officiels de la FPL. En cas de doute, contactez le service de la scolarité.",
      placeholder: "Posez votre question…", send: "Envoyer", typing: "Rédaction de la réponse",
      copy: "Copier", copied: "Copié", copyFailed: "Copie impossible", sources: "Sources", page: "p.",
      error: "Une erreur est survenue. Veuillez réessayer.", network: "Connexion impossible avec le serveur.",
      reindexing: "Réindexation en cours…", reindexed: "Index mis à jour",
      reindexDenied: "La réindexation est réservée à l’administrateur.",
      cleared: "Nouvelle conversation"
    },
    AR: {
      university: "جامعة عبد المالك السعدي", faculty: "الكلية متعددة التخصصات بالعرائش",
      suggestions: "أسئلة سريعة", suggestLang: "لغة الأسئلة المقترحة",
      pdfs: "ملفات PDF", segments: "مقاطع", reindex: "إعادة فهرسة الملفات", newChat: "محادثة جديدة",
      title: "المساعد الإداري للكلية", online: "متصل", offline: "غير متصل", checking: "جارٍ الاتصال…",
      answerLang: "لغة الأجوبة", menu: "فتح القائمة", close: "إغلاق القائمة",
      navigation: "التنقل", conversation: "المحادثة",
      welcomeTitle: "كيف يمكننا مساعدتك؟",
      welcomeText: "التسجيل، الشهادات، كشف النقط، الاستدراك، منحة Minhaty، تدريب نهاية الدراسة: اطرح سؤالك بالعربية أو الفرنسية أو الإنجليزية.",
      disclaimer: "الأجوبة مستمدة من الوثائق الرسمية للكلية. عند الشك، يرجى التواصل مع مصلحة الدراسة.",
      placeholder: "اكتب سؤالك هنا…", send: "إرسال", typing: "جارٍ إعداد الجواب",
      copy: "نسخ", copied: "تم النسخ", copyFailed: "تعذر النسخ", sources: "المصادر", page: "ص.",
      error: "حدث خطأ. يرجى المحاولة مرة أخرى.", network: "تعذر الاتصال بالخادم.",
      reindexing: "جارٍ إعادة الفهرسة…", reindexed: "تم تحديث الفهرس",
      reindexDenied: "إعادة الفهرسة مخصصة للمسؤول.",
      cleared: "محادثة جديدة"
    },
    EN: {
      university: "Abdelmalek Essaadi University", faculty: "Polydisciplinary Faculty of Larache",
      suggestions: "Quick questions", suggestLang: "Suggestion language",
      pdfs: "PDFs", segments: "Segments", reindex: "Reindex PDFs", newChat: "New conversation",
      title: "FPL Administrative Assistant", online: "Online", offline: "Offline", checking: "Connecting…",
      answerLang: "Answer language", menu: "Open menu", close: "Close menu",
      navigation: "Navigation", conversation: "Conversation",
      welcomeTitle: "How can we help you?",
      welcomeText: "Enrollment, certificates, transcripts, resits, Minhaty scholarship, PFE internship: ask your question in English, French or Arabic.",
      disclaimer: "Answers come from official FPL documents. If in doubt, contact the registrar's office.",
      placeholder: "Ask your question…", send: "Send", typing: "Writing the answer",
      copy: "Copy", copied: "Copied", copyFailed: "Copy failed", sources: "Sources", page: "p.",
      error: "Something went wrong. Please try again.", network: "Unable to reach the server.",
      reindexing: "Reindexing…", reindexed: "Index updated",
      reindexDenied: "Reindexing is reserved for the administrator.",
      cleared: "New conversation"
    }
  };

  var SUGGESTIONS = {
    FR: [
      "Quels documents faut-il pour obtenir une attestation de scolarité ?",
      "Comment fonctionne la compensation entre les modules ?",
      "Quelles pièces pour déposer ma convention de stage ?",
      "Que devient ma bourse Minhaty si je redouble ?"
    ],
    AR: [
      "ما هي وثائق التسجيل للطلبة الجدد بالكلية؟",
      "كيف أبرر غيابي عن الامتحان؟",
      "ماذا يحدث لمنحة Minhaty في حالة تكرار السنة؟",
      "ما هي شروط التسجيل في دورة الاستدراك؟"
    ],
    EN: [
      "What is the minimum grade to validate a module?",
      "When is the rattrapage session and which modules can I retake?",
      "What documents do I need to file a scholarship complaint?",
      "How do I get a school certificate?"
    ]
  };

  var COPY_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V6a2 2 0 0 1 2-2h9"/></svg>';

  var state = {
    mode: "AUTO",        // AUTO | FR | AR | EN, envoyé à /chat
    uiLang: "FR",        // change uniquement via le sélecteur d'en-tête
    suggestLang: "FR",
    status: "checking",
    busy: false,
    conversation: 0      // permet d'ignorer les réponses d'une conversation effacée
  };

  var $ = function (sel) { return document.querySelector(sel); };
  var $$ = function (sel) { return Array.prototype.slice.call(document.querySelectorAll(sel)); };

  var chat = $("#chat");
  var stream = $("#stream");
  var welcome = $("#welcome");
  var form = $("#composerForm");
  var input = $("#messageInput");
  var sendBtn = $("#sendBtn");
  var counter = $("#counter");
  var sidebar = $("#sidebar");
  var main = $("#main");
  var scrim = $("#scrim");
  var menuBtn = $("#menuBtn");
  var toastEl = $("#toast");
  var toastTimer = null;
  var mobile = window.matchMedia("(max-width: 900px)");

  /* ---------- Utilitaires ---------- */
  function t(key) { return I18N[state.uiLang][key]; }

  function store(key, value) {
    try {
      if (value === undefined) { return window.localStorage.getItem(key); }
      window.localStorage.setItem(key, value);
    } catch (err) { /* stockage indisponible : préférence non conservée */ }
    return null;
  }

  function isArabic(text) {
    var ar = (text.match(ARABIC_RE) || []).length;
    return ar > 0 && ar >= (text.match(LATIN_RE) || []).length;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  function timeLabel() {
    return new Date().toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  }

  function scrollToBottom() { chat.scrollTop = chat.scrollHeight; }

  function showToast(message) {
    toastEl.textContent = message;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 2600);
  }

  /* ---------- Markdown (le texte est échappé avant toute mise en forme) ---------- */
  function escapeHtml(text) {
    return text
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function inline(text) {
    return escapeHtml(text).split(/(`[^`]+`)/).map(function (part) {
      if (part.length > 2 && part.charAt(0) === "`" && part.slice(-1) === "`") {
        return "<code>" + part.slice(1, -1) + "</code>";
      }
      return part.replace(/\*\*([^*]+?)\*\*/g, "<strong>$1</strong>");
    }).join("");
  }

  function renderMarkdown(raw) {
    var html = "";
    var stack = [];   // listes ouvertes : { tag, indent }

    function closeLists(indent) {
      while (stack.length && stack[stack.length - 1].indent > indent) {
        html += "</li></" + stack.pop().tag + ">";
      }
    }

    String(raw).replace(/\r/g, "").split("\n").forEach(function (line) {
      var item = line.match(/^(\s*)(?:([-*•●])|(\d{1,3})[.)])\s+(.*)$/);
      if (item) {
        var indent = item[1].length;
        var tag = item[2] ? "ul" : "ol";
        closeLists(indent);
        var top = stack[stack.length - 1];
        if (top && top.indent === indent && top.tag !== tag) {
          html += "</li></" + stack.pop().tag + ">";
          top = stack[stack.length - 1];
        }
        if (top && top.indent === indent) {
          html += "</li>";
        } else {
          stack.push({ tag: tag, indent: indent });
          // conserve la numérotation si la liste reprend après un paragraphe
          html += tag === "ol" && item[3] !== "1" ? '<ol start="' + Number(item[3]) + '">' : "<" + tag + ">";
        }
        html += "<li>" + inline(item[4]);
        return;
      }
      if (!line.trim()) { return; }   // une ligne vide ne coupe pas la liste
      if (stack.length && /^\s{2,}/.test(line)) { html += "<br>" + inline(line.trim()); return; }
      closeLists(-1);
      var heading = line.match(/^\s*#{1,4}\s+(.*)$/);
      html += heading
        ? '<p class="md-h">' + inline(heading[1]) + "</p>"
        : "<p>" + inline(line.trim()) + "</p>";
    });
    closeLists(-1);
    return html;
  }

  /* ---------- Langue de l'interface ---------- */
  function applyUiLang(code) {
    state.uiLang = code;
    var root = document.documentElement;
    root.lang = code.toLowerCase();
    root.dir = code === "AR" ? "rtl" : "ltr";
    $$("[data-i18n]").forEach(function (node) { node.textContent = t(node.getAttribute("data-i18n")); });
    $$("[data-i18n-label]").forEach(function (node) { node.setAttribute("aria-label", t(node.getAttribute("data-i18n-label"))); });
    input.placeholder = t("placeholder");
    input.setAttribute("aria-label", t("placeholder"));
    setStatus(state.status);
    updateComposer();
  }

  function setMode(mode) {
    state.mode = mode;
    store("fpl.mode", mode);
    $$("[data-mode]").forEach(function (btn) {
      btn.setAttribute("aria-pressed", String(btn.getAttribute("data-mode") === mode));
    });
    // AUTO : l'interface garde sa langue, seules les réponses s'adaptent.
    if (mode !== "AUTO") {
      applyUiLang(mode);
      setSuggestLang(mode);
    }
  }

  /* ---------- Suggestions ---------- */
  function suggestionButton(question, className) {
    var btn = el("button", className, question);
    btn.type = "button";
    btn.dir = state.suggestLang === "AR" ? "rtl" : "ltr";
    btn.lang = state.suggestLang.toLowerCase();
    btn.addEventListener("click", function () { closeSidebar(); ask(question); });
    return btn;
  }

  function setSuggestLang(code) {
    state.suggestLang = code;
    $$("[data-suggest-lang]").forEach(function (tab) {
      tab.setAttribute("aria-pressed", String(tab.getAttribute("data-suggest-lang") === code));
    });
    var list = $("#suggestList");
    var cards = welcome.querySelector("#welcomeCards");
    list.textContent = "";
    cards.textContent = "";
    SUGGESTIONS[code].forEach(function (question) {
      var li = el("li");
      li.appendChild(suggestionButton(question, ""));
      list.appendChild(li);
      cards.appendChild(suggestionButton(question, "welcome-card"));
    });
  }

  /* ---------- Messages ---------- */
  function addMessage(role, bubble, meta) {
    var wrap = el("div", "msg " + role);
    wrap.appendChild(bubble);
    if (meta) { wrap.appendChild(meta); }
    stream.appendChild(wrap);
    return wrap;
  }

  function addUserMessage(text) {
    welcome.remove();
    var bubble = el("div", "bubble", text);
    bubble.dir = isArabic(text) ? "rtl" : "ltr";
    var meta = el("div", "msg-meta");
    meta.appendChild(el("span", "time", timeLabel()));
    addMessage("user", bubble, meta);
    scrollToBottom();
  }

  function addTyping() {
    var bubble = el("div", "bubble");
    var dots = el("span", "typing");
    dots.setAttribute("role", "img");
    dots.setAttribute("aria-label", t("typing"));
    for (var i = 0; i < 3; i++) { dots.appendChild(el("i")); }
    bubble.appendChild(dots);
    return addMessage("bot", bubble);
  }

  function documentUrl(src) {
    return "/documents/" + String(src.file).split("/").map(encodeURIComponent).join("/") +
      "#page=" + encodeURIComponent(src.page);
  }

  function buildSources(sources, dict) {
    var box = el("div", "sources");
    box.appendChild(el("span", "sources-label", dict.sources));
    sources.forEach(function (src) {
      var link = el("a", "source-pill");
      link.href = documentUrl(src);
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.dir = "ltr";
      link.textContent = "📄 " + src.file + " · " + (dict === I18N.AR ? "p." : dict.page) + " " + src.page;
      box.appendChild(link);
    });
    return box;
  }

  function addBotMessage(data) {
    var code = data.language && LANGS.indexOf(data.language.code) > -1 ? data.language.code : state.uiLang;
    var dict = I18N[code];
    var bubble = el("div", "bubble");
    bubble.dir = code === "AR" ? "rtl" : "ltr";
    bubble.lang = code.toLowerCase();
    var body = el("div", "md");
    body.innerHTML = renderMarkdown(data.answer);
    bubble.appendChild(body);
    if (data.sources && data.sources.length) { bubble.appendChild(buildSources(data.sources, dict)); }

    var meta = el("div", "msg-meta");
    meta.appendChild(el("span", "badge", code));
    var copy = el("button", "copy-btn");
    copy.type = "button";
    copy.innerHTML = COPY_ICON;
    var label = el("span", "", dict.copy);
    copy.appendChild(label);
    copy.addEventListener("click", function () { copyText(data.answer, copy, label, dict); });
    meta.appendChild(copy);
    meta.appendChild(el("span", "time", timeLabel()));
    if (typeof data.response_time === "number") {
      var duration = el("span", "time", data.response_time + " s");
      duration.dir = "ltr";
      meta.appendChild(duration);
    }

    var wrap = addMessage("bot", bubble, meta);
    // montre le début d'une longue réponse plutôt que sa fin
    chat.scrollTop = Math.min(
      chat.scrollHeight,
      chat.scrollTop + wrap.getBoundingClientRect().top - chat.getBoundingClientRect().top - 12
    );
  }

  function addError(message) {
    var bubble = el("div", "bubble error", message);
    bubble.dir = isArabic(message) ? "rtl" : "ltr";
    addMessage("bot", bubble).setAttribute("role", "alert");
    scrollToBottom();
  }

  function copyText(text, button, label, dict) {
    var plain = String(text).replace(/\*\*|`/g, "");
    function done() {
      label.textContent = dict.copied;
      button.classList.add("done");
      setTimeout(function () { label.textContent = dict.copy; button.classList.remove("done"); }, 1600);
    }
    function fallback() {   // HTTP sur le réseau local : pas d'API clipboard
      var area = el("textarea");
      area.value = plain;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
      area.remove();
      if (ok) { done(); } else { showToast(dict.copyFailed); }
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(plain).then(done, fallback);
    } else {
      fallback();
    }
  }

  /* ---------- Serveur ---------- */
  function requestJson(url, options) {
    var controller = new AbortController();
    var timer = setTimeout(function () { controller.abort(); }, TIMEOUT_MS);
    options = options || {};
    options.signal = controller.signal;
    return fetch(url, options)
      .then(function (res) {
        return res.json()
          .catch(function () { return {}; })
          .then(function (data) { return { ok: res.ok, status: res.status, data: data }; });
      })
      .finally(function () { clearTimeout(timer); });
  }

  function clearServerMemory() {
    return fetch("/clear", { method: "POST" }).catch(function () {});
  }

  function ask(text) {
    var message = String(text || "").trim().slice(0, MAX_CHARS);
    if (!message || state.busy) { return; }
    var conversation = state.conversation;
    addUserMessage(message);
    input.value = "";
    state.busy = true;
    updateComposer();
    var typing = addTyping();
    scrollToBottom();

    requestJson("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message, lang: state.mode })
    })
      .then(function (result) {
        if (conversation !== state.conversation) { clearServerMemory(); return; }
        typing.remove();
        setStatus("online");
        if (!result.ok || !result.data.answer) { addError(result.data.error || t("error")); return; }
        addBotMessage(result.data);
      })
      .catch(function (err) {
        if (conversation !== state.conversation) { return; }
        typing.remove();
        if (err.name !== "AbortError") { setStatus("offline"); }
        addError(t("network"));
      })
      .finally(function () {
        if (conversation !== state.conversation) { return; }
        state.busy = false;
        updateComposer();
        if (!mobile.matches) { input.focus(); }
      });
  }

  function setStatus(status) {
    state.status = status;
    $("#status").setAttribute("data-state", status);
    $("#statusText").textContent = t(status);
  }

  function checkHealth() {
    requestJson("/health")
      .then(function (result) {
        if (!result.ok) { setStatus("offline"); return; }
        setStatus("online");
        if (typeof result.data.pdfs === "number") { $("#pdfCount").textContent = result.data.pdfs; }
        if (typeof result.data.indexed_chunks === "number") { $("#chunkCount").textContent = result.data.indexed_chunks; }
      })
      .catch(function () { setStatus("offline"); });
  }

  function reindex() {
    var btn = $("#reindexBtn");
    btn.disabled = true;
    btn.classList.add("is-busy");
    showToast(t("reindexing"));
    // pas de délai d'abandon : l'indexation peut être longue
    fetch("/reindex", { method: "POST" })
      .then(function (res) {
        if (res.status === 403) { showToast(t("reindexDenied")); return null; }
        return res.json().then(function (data) {
          if (data.status !== "ok") { throw new Error(data.message || "reindex"); }
          $("#pdfCount").textContent = data.pdf_count;
          $("#chunkCount").textContent = data.indexed_chunks;
          showToast(t("reindexed") + " · " + data.pdf_count + " " + t("pdfs"));
        });
      })
      .catch(function () { showToast(t("error")); })
      .finally(function () {
        btn.disabled = false;
        btn.classList.remove("is-busy");
      });
  }

  function newConversation() {
    state.conversation += 1;
    state.busy = false;
    clearServerMemory();
    stream.textContent = "";
    stream.appendChild(welcome);
    setSuggestLang(state.suggestLang);
    chat.scrollTop = 0;
    input.value = "";
    updateComposer();
    closeSidebar();
    showToast(t("cleared"));
  }

  /* ---------- Saisie ---------- */
  function updateComposer() {
    var value = input.value;
    input.dir = value ? (isArabic(value) ? "rtl" : "ltr") : document.documentElement.dir;
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 160) + "px";
    counter.textContent = value.length + "/" + MAX_CHARS;
    counter.classList.toggle("warn", value.length > MAX_CHARS - 200);
    sendBtn.disabled = state.busy || !value.trim();
  }

  /* ---------- Tiroir mobile ---------- */
  function openSidebar() {
    sidebar.classList.add("open");
    scrim.hidden = false;
    main.inert = true;
    menuBtn.setAttribute("aria-expanded", "true");
    $("#closeBtn").focus();
  }

  function closeSidebar() {
    if (!sidebar.classList.contains("open")) { return; }
    sidebar.classList.remove("open");
    scrim.hidden = true;
    main.inert = false;
    menuBtn.setAttribute("aria-expanded", "false");
    menuBtn.focus();
  }

  /* ---------- Événements ---------- */
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    ask(input.value);
  });
  input.addEventListener("input", updateComposer);
  input.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      ask(input.value);
    }
  });
  $$("[data-mode]").forEach(function (btn) {
    btn.addEventListener("click", function () { setMode(btn.getAttribute("data-mode")); });
  });
  $$("[data-suggest-lang]").forEach(function (tab) {
    tab.addEventListener("click", function () { setSuggestLang(tab.getAttribute("data-suggest-lang")); });
  });
  $("#reindexBtn").addEventListener("click", reindex);
  $("#clearBtn").addEventListener("click", newConversation);
  menuBtn.addEventListener("click", openSidebar);
  $("#closeBtn").addEventListener("click", closeSidebar);
  scrim.addEventListener("click", closeSidebar);
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") { closeSidebar(); }
  });
  mobile.addEventListener("change", closeSidebar);

  var saved = store("fpl.mode");
  applyUiLang("FR");
  setSuggestLang("FR");
  setMode(LANGS.indexOf(saved) > -1 ? saved : "AUTO");
  checkHealth();
})();
