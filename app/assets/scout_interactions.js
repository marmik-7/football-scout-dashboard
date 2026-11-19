(function () {
    "use strict";

    window.addEventListener("keydown", function (e) {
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
                    }
                }, 80);
            }
            return;
        }

        // Keyboard shortcut "/" focuses the quick header search when not typing in an input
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
        if (searchInput) {
            e.preventDefault();
            searchInput.focus();
            searchInput.click();
        }
    }, true);
})();
