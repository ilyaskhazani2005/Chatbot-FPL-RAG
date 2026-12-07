/* FPL AdminBot — interface (thème clair, FR / AR / EN, RTL natif) */
(function () {
  "use strict";

  var ARABIC_RE = /[؀-ۿݐ-ݿࢠ-ࣿ]/g;
  var LATIN_RE = /[A-Za-zÀ-ÿ]/g;

  var I18N = {
    FR: {
      suggestions: "Questions rapides", pdfs: "PDF", segments: "Segments",
      reindex: "Réindexer les PDF", clear: "Effacer la conversation",
      title: "Assistant administratif intelligent", online: "En ligne · FR / AR / EN",
      welcomeTitle: "Bienvenue à la FPL",
      welcomeText: "Posez votre question administrative en français, en arabe ou en anglais : inscription, attestation, relevé de notes, rattrapage, bourse Minhaty, stage PFE.",
      disclaimer: "Les réponses proviennent uniquement des documents officiels de la FPL. En cas de doute, contactez le service de la scolarité.",
      placeholder: "Posez votre question…", copy: "Copier", copied: "Copié", sources: "Sources",
      page: "p.", error: "Une erreur est survenue. Veuillez réessayer.",
      network: "Connexion impossible avec le serveur.", reindexing: "Réindexation en cours…",
      reindexed: "Index mis à jour", cleared: "Conversation effacée", send: "Envoyer"
    },
    AR: {
      suggestions: "أسئلة سريعة", pdfs: "ملفات PDF", segments: "مقاطع",
      reindex: "إعادة فهرسة الملفات", clear: "مسح المحادثة",
      title: "المساعد الإداري الذكي", online: "متصل · FR / AR / EN",
      welcomeTitle: "مرحباً بكم في الكلية متعددة التخصصات بالعرائش",
      welcomeText: "اطرح سؤالك الإداري بالفرنسية أو العربية أو الإنجليزية: التسجيل، شهادة التسجيل، كشف النقط، الاستدراك، منحة Minhaty، تدريب نهاية الدراسة.",
      disclaimer: "الأجوبة مستمدة حصراً من الوثائق الرسمية للكلية. عند الشك، يرجى التواصل مع مصلحة الدراسة.",
      placeholder: "اكتب سؤالك هنا…", copy: "نسخ", copied: "تم النسخ", sources: "المصادر",
      page: "ص.", error: "حدث خطأ. يرجى المحاولة مرة أخرى.",
      network: "تعذر الاتصال بالخادم.", reindexing: "جارٍ إعادة الفهرسة…",
      reindexed: "تم تحديث الفهرس", cleared: "تم مسح المحادثة", send: "إرسال"
    },
    EN: {
      suggestions: "Quick questions", pdfs: "PDFs", segments: "Segments",
      reindex: "Reindex PDFs", clear: "Clear conversation",
      title: "Intelligent administrative assistant", online: "Online · FR / AR / EN",
      welcomeTitle: "Welcome to FPL",
      welcomeText: "Ask your administrative question in French, Arabic or English: enrollment, certificates, transcripts, resit exams, Minhaty scholarship, PFE internship.",
      disclaimer: "Answers come exclusively from official FPL documents. If in doubt, contact the registrar's office.",
      placeholder: "Ask your question…", copy: "Copy", copied: "Copied", sources: "Sources",
      page: "p.", error: "Something went wrong. Please try again.",
      network: "Unable to reach the server.", reindexing: "Reindexing…",
      reindexed: "Index updated", cleared: "Conversation cleared", send: "Send"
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

  var state = { uiLang: "FR", suggestLang: "FR", busy: false };

  var $ = function (sel, root) { return (root || document).querySelector(sel); };
  var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

  var chat = $("#chat");
  var welcome = $("#welcome");
  var form = $("#composerForm");
  var input = $("#messageInput");
  var sendBtn = $("#sendBtn");
  var counter = $("#counter");
  var sidebar = $("#sidebar");
  var scrim = $("#scrim");
  var toastEl = $("#toast");
  var toastTimer = null;

  function isArabic(text) {
    var ar = (text.match(ARABIC_RE) || []).length;
    if (!ar) { return false; }
    var la = (text.match(LATIN_RE) || []).length;
    return ar >= la;
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) { node.className = className; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }

  function escapeHtml(text) {
    return text
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function inline(text) {
    return escapeHtml(text).replace(/\*\*([^*]+?)\*\*/g, "<strong>$1</strong>");
  }

  function renderMarkdown(raw) {
    var lines = String(raw).replace(/\r/g, "").split("\n");
    var html = "";
    var inList = false;
    var lastItemOpen = false;

    function closeList() {
      if (inList) { html += (lastItemOpen ? "</li>" : "") + "</ul>"; }
      inList = false;
      lastItemOpen = false;
    }

    lines.forEach(function (line) {
      var bullet = line.match(/^\s*(?:[-*•●])\s+(.*)$/);
      if (bullet) {
        if (!inList) { html += "<ul>"; inList = true; }
        else if (lastItemOpen) { html += "</li>"; }
        html += "<li>" + inline(bullet[1]);
        lastItemOpen = true;
        return;
      }
      if (inList && lastItemOpen && /^\s{2,}\S/.test(line)) {
        html += "<br>" + inline(line.trim());
        return;
      }
      if (!line.trim()) { closeList(); return; }
      closeList();
      html += "<p>" + inline(line.trim()) + "</p>";
    });
    closeList();
    return html;
  }

  function showToast(message) {
    toastEl.textContent = message;
    toastEl.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toastEl.hidden = true; }, 2400);
  }

  function timeLabel() {
    return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function scrollToBottom() {
    chat.scrollTop = chat.scrollHeight;
  }

  window.makeEmblem = function () {
    var ns = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 64 64");
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Emblème FPL Larache");
    var use = document.createElementNS(ns, "use");
    use.setAttribute("href", "#fpl-emblem");
    svg.appendChild(use);
    return svg;
  };

  function checkLogos() {
    $$("img[data-logo]").forEach(function (img) {
      if (img.complete && img.naturalWidth === 0) {
        img.replaceWith(window.makeEmblem());
      }
    });
  }

  function applyUiLang(code) {
    var t = I18N[code] || I18N.FR;
    state.uiLang = code;
    $$("[data-i18n]").forEach(function (node) {
      var key = node.getAttribute("data-i18n");
      if (t[key]) { node.textContent = t[key]; }
    });
    input.placeholder = t.placeholder;
    sendBtn.setAttribute("aria-label", t.send);
    document.documentElement.lang = code.toLowerCase();
    $$(".lang-chip").forEach(function (chip) {
      chip.classList.toggle("is-active", chip.getAttribute("data-lang") === code);
    });
    var rtl = code === "AR";
    ["welcome", "disclaimer"].forEach(function (id) {
      var node = id === "welcome" ? welcome : $(".disclaimer");
      if (node) { node.setAttribute("dir", rtl ? "rtl" : "ltr"); }
    });
  }

  function renderSuggestions() {
    var list = $("#suggestList");
    var cards = $("#welcomeCards");
    var items = SUGGESTIONS[state.suggestLang];
    var rtl = state.suggestLang === "AR";
    list.innerHTML = "";
    items.forEach(function (question) {
      var li = el("li");
      var btn = el("button", "", question);
      btn.type = "button";
      btn.setAttribute("dir", rtl ? "rtl" : "ltr");
      btn.addEventListener("click", function () { ask(question); closeSidebar(); });
      li.appendChild(btn);
      list.appendChild(li);
    });

    if (cards) {
      cards.innerHTML = "";
      items.slice(0, 3).forEach(function (question) {
        var card = el("button", "welcome-card", question);
        card.type = "button";
        card.setAttribute("dir", rtl ? "rtl" : "ltr");
        card.addEventListener("click", function () { ask(question); });
        cards.appendChild(card);
      });
    }
  }

  function setSuggestLang(code) {
    state.suggestLang = code;
    $$(".tab").forEach(function (tab) {
      var active = tab.getAttribute("data-suggest-lang") === code;
      tab.classList.toggle("is-active", active);
      tab.setAttribute("aria-selected", active ? "true" : "false");
    });
    renderSuggestions();
  }

  function hideWelcome() {
    if (welcome && welcome.parentNode) { welcome.remove(); }
  }

  function addUserMessage(text) {
    hideWelcome();
    var rtl = isArabic(text);
    var wrap = el("div", "msg user");
    var bubble = el("div", "bubble");
    bubble.setAttribute("dir", rtl ? "rtl" : "ltr");
    bubble.textContent = text;
    var meta = el("div", "msg-meta");
    meta.appendChild(el("span", "time", timeLabel()));
    wrap.appendChild(bubble);
    wrap.appendChild(meta);
    chat.appendChild(wrap);
    scrollToBottom();
  }

  function addTyping() {
    var wrap = el("div", "msg bot");
    wrap.id = "typing";
    var bubble = el("div", "bubble");
    var dots = el("span", "typing");
    dots.setAttribute("aria-label", "…");
    dots.appendChild(el("i"));
    dots.appendChild(el("i"));
    dots.appendChild(el("i"));
    bubble.appendChild(dots);
    wrap.appendChild(bubble);
    chat.appendChild(wrap);
    scrollToBottom();
  }

  function removeTyping() {
    var node = $("#typing");
    if (node) { node.remove(); }
  }

  function buildSources(sources, rtl, t) {
    var box = el("div", "sources");
    box.setAttribute("dir", rtl ? "rtl" : "ltr");
    box.appendChild(el("span", "sources-label", t.sources));
    sources.forEach(function (src) {
      var link = el("a", "source-chip");
      link.href = src.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.title = src.file;
      link.appendChild(document.createTextNode("📄 " + src.file + " "));
      link.appendChild(el("span", "pg", t.page + " " + src.page));
      box.appendChild(link);
    });
    return box;
  }

  function addBotMessage(payload) {
    var code = (payload.language && payload.language.code) || "FR";
    var t = I18N[code] || I18N.FR;
    var rtl = code === "AR";
    var wrap = el("div", "msg bot");
    var bubble = el("div", "bubble");
    bubble.setAttribute("dir", rtl ? "rtl" : "ltr");
    bubble.innerHTML = renderMarkdown(payload.answer);

    if (payload.sources && payload.sources.length) {
      bubble.appendChild(buildSources(payload.sources, rtl, t));
    }

    var meta = el("div", "msg-meta");
    meta.appendChild(el("span", "badge", code));
    var copy = el("button", "copy-btn", t.copy);
    copy.type = "button";
    copy.addEventListener("click", function () { copyText(payload.answer, copy, t); });
    meta.appendChild(copy);
    var info = timeLabel();
    if (typeof payload.response_time === "number") { info += " · " + payload.response_time + " s"; }
    meta.appendChild(el("span", "time", info));

    wrap.appendChild(bubble);
    wrap.appendChild(meta);
    chat.appendChild(wrap);
    scrollToBottom();
  }

  function addError(message, code) {
    var wrap = el("div", "msg bot");
    var bubble = el("div", "bubble error", message);
    bubble.setAttribute("dir", code === "AR" ? "rtl" : "ltr");
    wrap.appendChild(bubble);
    chat.appendChild(wrap);
    scrollToBottom();
  }

  function copyText(text, button, t) {
    var plain = String(text).replace(/\*\*/g, "");
    var done = function () {
      button.textContent = t.copied;
      button.classList.add("done");
      setTimeout(function () { button.textContent = t.copy; button.classList.remove("done"); }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(plain).then(done, function () { fallbackCopy(plain, done); });
    } else {
      fallbackCopy(plain, done);
    }
  }

  function fallbackCopy(text, done) {
    var area = document.createElement("textarea");
    area.value = text;
    area.setAttribute("readonly", "");
    area.style.position = "fixed";
    area.style.opacity = "0";
    document.body.appendChild(area);
    area.select();
    try { document.execCommand("copy"); done(); } catch (err) { showToast("Copy failed"); }
    area.remove();
  }

  function setBusy(busy) {
    state.busy = busy;
    sendBtn.disabled = busy || !input.value.trim();
  }

  function ask(text) {
    var message = String(text || "").trim();
    if (!message || state.busy) { return; }
    addUserMessage(message);
    input.value = "";
    updateComposer();
    setBusy(true);
    addTyping();

    fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: message })
    })
      .then(function (res) {
        return res.json().catch(function () { return {}; }).then(function (data) {
          return { ok: res.ok, data: data };
        });
      })
      .then(function (result) {
        removeTyping();
        if (!result.ok || !result.data.answer) {
          addError(result.data.error || I18N[state.uiLang].error, state.uiLang);
          return;
        }
        var code = (result.data.language && result.data.language.code) || "FR";
        applyUiLang(code);
        addBotMessage(result.data);
      })
      .catch(function () {
        removeTyping();
        addError(I18N[state.uiLang].network, state.uiLang);
      })
      .then(function () {
        setBusy(false);
        input.focus();
      });
  }

  function updateComposer() {
    var value = input.value;
    input.setAttribute("dir", isArabic(value) ? "rtl" : "ltr");
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 160) + "px";
    counter.textContent = value.length + "/1500";
    counter.classList.toggle("warn", value.length > 1300);
    sendBtn.disabled = state.busy || !value.trim();
    sendBtn.classList.toggle("rtl", isArabic(value));
  }

  function reindex() {
    var btn = $("#reindexBtn");
    var t = I18N[state.uiLang];
    btn.disabled = true;
    btn.classList.add("is-busy");
    showToast(t.reindexing);
    fetch("/reindex", { method: "POST" })
      .then(function (res) { return res.json(); })
      .then(function (data) {
        if (data.status !== "ok") { throw new Error(data.message || "error"); }
        $("#pdfCount").textContent = data.pdf_count;
        $("#chunkCount").textContent = data.indexed_chunks;
        showToast(t.reindexed + " · " + data.pdf_count + " PDF · " + data.indexed_chunks);
      })
      .catch(function () { showToast(t.error); })
      .then(function () {
        btn.disabled = false;
        btn.classList.remove("is-busy");
      });
  }

  function clearConversation() {
    fetch("/clear", { method: "POST" }).catch(function () {});
    $$(".msg").forEach(function (node) { node.remove(); });
    if (!$("#welcome")) {
      chat.appendChild(welcome);
      renderSuggestions();
    }
    showToast(I18N[state.uiLang].cleared);
    closeSidebar();
  }

  function openSidebar() { sidebar.classList.add("open"); scrim.hidden = false; }
  function closeSidebar() { sidebar.classList.remove("open"); scrim.hidden = true; }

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
  $$(".tab").forEach(function (tab) {
    tab.addEventListener("click", function () { setSuggestLang(tab.getAttribute("data-suggest-lang")); });
  });
  $("#reindexBtn").addEventListener("click", reindex);
  $("#clearBtn").addEventListener("click", clearConversation);
  $("#menuBtn").addEventListener("click", openSidebar);
  scrim.addEventListener("click", closeSidebar);
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape") { closeSidebar(); }
  });

  applyUiLang("FR");
  renderSuggestions();
  updateComposer();
  checkLogos();
  window.addEventListener("load", checkLogos);
})();
