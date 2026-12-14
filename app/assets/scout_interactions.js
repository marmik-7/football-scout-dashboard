(function () {
    "use strict";

    function getPaletteItems() {
        return Array.prototype.slice.call(
            document.querySelectorAll("#cmd-palette-results a.scout-cmd-nav-link")
        );
    }

    function setActivePaletteIndex(items, nextIdx) {
        if (!items.length) {
            return -1;
        }
        var clamped = ((nextIdx % items.length) + items.length) % items.length;
        items.forEach(function (el, idx) {
            var row = el.closest(".scout-cmd-result") || el;
            if (idx === clamped) {
                row.classList.add("scout-cmd-result--active");
                if (row.scrollIntoView) {
                    row.scrollIntoView({ block: "nearest" });
                }
            } else {
                row.classList.remove("scout-cmd-result--active");
            }
        });
        return clamped;
    }

    function getActivePaletteIndex(items) {
        for (var i = 0; i < items.length; i++) {
            var row = items[i].closest(".scout-cmd-result") || items[i];
            if (row.classList.contains("scout-cmd-result--active")) {
                return i;
            }
        }
        return -1;
    }

    window.addEventListener("click", function (e) {
        if (e.target && e.target.closest && e.target.closest("#header-cmd-trigger")) {
            setTimeout(function () {
                var paletteInput = document.getElementById("cmd-palette-input");
                if (paletteInput) {
                    paletteInput.focus();
                    paletteInput.select();
                }
            }, 90);
        }
    });

    window.addEventListener(
        "keydown",
        function (e) {
            // Cmd+K / Ctrl+K opens or toggles the global Command Palette modal
            if ((e.metaKey || e.ctrlKey) && (e.key === "k" || e.key === "K")) {
                e.preventDefault();
                var trigger = document.getElementById("header-cmd-trigger");
                if (trigger) {
                    trigger.click();
                    setTimeout(function () {
                        var paletteInput = document.getElementById("cmd-palette-input");
                        if (paletteInput) {
                            paletteInput.focus();
                            paletteInput.select();
                        }
                    }, 80);
                }
                return;
            }

            // Keyboard navigation inside open Command Palette
            var paletteInput = document.getElementById("cmd-palette-input");
            if (paletteInput && document.activeElement === paletteInput) {
                var items = getPaletteItems();
                if (e.key === "ArrowDown") {
                    e.preventDefault();
                    var curDown = getActivePaletteIndex(items);
                    setActivePaletteIndex(items, curDown + 1);
                    return;
                }
                if (e.key === "ArrowUp") {
                    e.preventDefault();
                    var curUp = getActivePaletteIndex(items);
                    setActivePaletteIndex(items, curUp <= 0 ? items.length - 1 : curUp - 1);
                    return;
                }
                if (e.key === "Enter" && items.length > 0) {
                    e.preventDefault();
                    var curEnter = getActivePaletteIndex(items);
                    var target = items[curEnter >= 0 ? curEnter : 0];
                    if (target) {
                        target.click();
                    }
                    return;
                }
            }

            // Keyboard shortcut "/" focuses quick search (or opens palette on narrow viewports)
            if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey) {
                return;
            }
            var active = document.activeElement;
            if (
                active &&
                (active.tagName === "INPUT" ||
                    active.tagName === "TEXTAREA" ||
                    active.tagName === "SELECT" ||
                    active.isContentEditable)
            ) {
                return;
            }
            var searchInput = document.getElementById("header-global-search");
            if (searchInput && searchInput.offsetParent !== null) {
                e.preventDefault();
                searchInput.focus();
                searchInput.click();
                return;
            }
            var cmdTrigger = document.getElementById("header-cmd-trigger");
            if (cmdTrigger) {
                e.preventDefault();
                cmdTrigger.click();
                setTimeout(function () {
                    var input = document.getElementById("cmd-palette-input");
                    if (input) {
                        input.focus();
                    }
                }, 80);
            }
        },
        true
    );

    // Non-shifting floating toast auto-dismiss and close button handling
    var toastTimer = null;
    function wireToastSlot() {
        var slot = document.getElementById("shortlist-feedback-banner");
        if (!slot) {
            return;
        }
        var alertEl = slot.querySelector(".scout-toast-alert");
        if (!alertEl) {
            return;
        }
        alertEl.style.display = "";
        var closeBtn = alertEl.querySelector("button");
        if (closeBtn && !closeBtn.dataset.tlBound) {
            closeBtn.dataset.tlBound = "1";
            closeBtn.addEventListener("click", function () {
                alertEl.style.display = "none";
            });
        }
        if (toastTimer) {
            clearTimeout(toastTimer);
        }
        toastTimer = setTimeout(function () {
            if (alertEl && alertEl.parentNode) {
                alertEl.style.display = "none";
            }
        }, 3500);
    }

    var toastObserver = new MutationObserver(function (mutations) {
        for (var i = 0; i < mutations.length; i++) {
            if (mutations[i].target && mutations[i].target.id === "shortlist-feedback-banner") {
                wireToastSlot();
                return;
            }
        }
    });

    function syncCompareButtons(queue) {
        var q = Array.isArray(queue) ? queue : null;
        if (!q) {
            try {
                var stored = window.localStorage.getItem("scout-compare-queue");
                q = stored ? JSON.parse(stored) : [];
            } catch (_e) {
                q = [];
            }
        }
        if (!Array.isArray(q)) {
            q = [];
        }
        var btns = document.querySelectorAll("[data-compare-player]");
        btns.forEach(function (btn) {
            var uid = btn.getAttribute("data-compare-player");
            var active = q.indexOf(uid) !== -1;
            if (btn.classList.contains("is-queued") !== active) {
                btn.classList.toggle("is-queued", active);
            }
            var labelEl = btn.querySelector(".tl-queue-label");
            var idleText = btn.getAttribute("data-queue-compact") === "1" ? "+ Queue" : "+ Compare";
            var nextText = active ? "✓ Queued" : idleText;
            if (labelEl && labelEl.textContent !== nextText) {
                labelEl.textContent = nextText;
            }
        });
    }
    window.__tlSyncCompareButtons = syncCompareButtons;

    function fireCompareAction(payload) {
        window.__tlCompareAction = payload;
        var sigBtn = document.getElementById("tl-compare-signal-btn");
        if (sigBtn) {
            sigBtn.click();
        }
    }

    document.addEventListener(
        "click",
        function (e) {
            var addBtn = e.target.closest("[data-compare-player]");
            if (addBtn) {
                e.preventDefault();
                e.stopPropagation();
                var playerId = addBtn.getAttribute("data-compare-player");
                if (playerId) {
                    fireCompareAction({ action: "toggle", player: playerId });
                }
                return;
            }
            var remBtn = e.target.closest("[data-compare-remove]");
            if (remBtn) {
                e.preventDefault();
                e.stopPropagation();
                var remId = remBtn.getAttribute("data-compare-remove");
                if (remId) {
                    fireCompareAction({ action: "remove", player: remId });
                }
                return;
            }
            var clrBtn = e.target.closest("[data-compare-clear]");
            if (clrBtn) {
                e.preventDefault();
                e.stopPropagation();
                fireCompareAction({ action: "clear" });
            }
        },
        true
    );

    var syncRafPending = false;
    function scheduleCompareSync() {
        if (syncRafPending) {
            return;
        }
        syncRafPending = true;
        requestAnimationFrame(function () {
            syncRafPending = false;
            syncCompareButtons();
        });
    }

    function startToastObserver() {
        if (document.body) {
            toastObserver.observe(document.body, { childList: true, subtree: true });
            var btnObserver = new MutationObserver(function () {
                scheduleCompareSync();
            });
            btnObserver.observe(document.body, { childList: true, subtree: true });
            syncCompareButtons();
        }
    }
    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", startToastObserver);
    } else {
        startToastObserver();
    }
})();
