/* Ensure Dash dcc.Graph charts resize cleanly to their container width (including post-mount layout transitions) */
(function () {
    "use strict";

    var observedContainers = new WeakSet();
    var rafPending = false;

    var sharedResizeObserver =
        typeof ResizeObserver !== "undefined"
            ? new ResizeObserver(function (entries) {
                  entries.forEach(function (entry) {
                      checkAndResize(entry.target);
                  });
              })
            : null;

    function checkAndResize(container) {
        if (!container || container.clientWidth <= 0 || container.clientHeight <= 0) {
            return;
        }
        var svg = container.querySelector("svg.main-svg");
        var plotNode = container.querySelector(".js-plotly-plot");
        if (!svg || !plotNode) {
            return;
        }

        var svgWidth = parseFloat(svg.getAttribute("width") || "0");
        var containerWidth = container.clientWidth;

        if (Math.abs(svgWidth - containerWidth) > 4 && window.Plotly && window.Plotly.Plots) {
            try {
                window.Plotly.Plots.resize(plotNode);
            } catch (_err) {}
        }
    }

    function scanAll() {
        rafPending = false;
        var containers = document.querySelectorAll(".scout-chart-container");
        containers.forEach(function (container) {
            if (sharedResizeObserver && !observedContainers.has(container)) {
                observedContainers.add(container);
                sharedResizeObserver.observe(container);
            }
            checkAndResize(container);
        });
    }

    function scheduleScan() {
        if (rafPending) {
            return;
        }
        rafPending = true;
        requestAnimationFrame(scanAll);
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", scheduleScan);
    } else {
        scheduleScan();
    }

    var mo = new MutationObserver(function (mutations) {
        for (var i = 0; i < mutations.length; i++) {
            var added = mutations[i].addedNodes;
            for (var j = 0; j < added.length; j++) {
                var node = added[j];
                if (node.nodeType === 1) {
                    if (
                        (node.classList && node.classList.contains("scout-chart-container")) ||
                        (node.querySelector && node.querySelector(".scout-chart-container"))
                    ) {
                        scheduleScan();
                        return;
                    }
                }
            }
        }
    });

    function startObserver() {
        var target = document.querySelector(".scout-main-canvas") || document.body || document.documentElement;
        if (target) {
            mo.observe(target, { childList: true, subtree: true });
        }
        scheduleScan();
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", startObserver);
    } else {
        startObserver();
    }

    window.addEventListener("load", scheduleScan);
})();
