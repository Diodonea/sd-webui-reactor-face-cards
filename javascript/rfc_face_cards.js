// ReActor Face Cards: card clicks drive the ReActor panel of the same tab (txt2img / img2img).
(function() {
    function reactorPanel(tabname) {
        const box = gradioApp().getElementById(tabname + "_rfc_pick");
        return box ? { box: box, accordion: box.closest(".input-accordion, .gradio-accordion") } : null;
    }

    // ReActor shows the "Choose Face Model" column only when its "Face Model" source is clicked.
    function selectFaceModelSource(accordion) {
        if (!accordion) return;
        const radio = Array.from(accordion.querySelectorAll("input[type=radio]")).find((r) => r.value === "Face Model");
        if (radio && !radio.checked) radio.click();
    }

    function enableReactor(accordion) {
        if (!accordion || (typeof opts !== "undefined" && opts.rfc_enable_reactor_on_click === false)) return;
        const check = accordion.querySelector(".label-wrap input[type=checkbox]");
        if (check && !check.checked) check.click();
    }

    window.rfcPickFace = function(event, tabname, faceModel) {
        if (event) {
            event.stopPropagation();
            event.preventDefault();
        }
        const panel = reactorPanel(tabname);
        if (!panel) {
            console.warn("[ReActor Face Cards] ReActor panel not found in " + tabname);
            return false;
        }
        enableReactor(panel.accordion);
        selectFaceModelSource(panel.accordion);

        const input = panel.box.querySelector("textarea, input");
        input.value = faceModel + "\u0001" + Date.now();  // the stamp makes picking the same face again count too
        updateInput(input);

        const card = event && event.target ? event.target.closest(".card") : null;
        if (card) {
            card.classList.add("rfc-picked");
            setTimeout(() => card.classList.remove("rfc-picked"), 600);
        }
        return false;
    };

    window.rfcMakePreviews = async function(event, tabname) {
        if (event) event.stopPropagation();
        const btn = gradioApp().getElementById(tabname + "_rfc_previews");
        if (!btn || btn.classList.contains("rfc-busy")) return;
        btn.classList.add("rfc-busy");
        try {
            const r = await fetch("./reactor-face-cards/previews", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ only_missing: true }),
            });
            const data = await r.json();
            const refresh = gradioApp().getElementById(tabname + "_models_reactor_extra_refresh");
            if (refresh) refresh.click();
            let msg = data.error ? data.error : "Previews made: " + data.done.length;
            if (data.failed && data.failed.length) msg += "\nNo face found or error: " + data.failed.join(", ");
            if (!data.error && data.done.length === 0 && !(data.failed && data.failed.length)) msg = "Every face model already has a preview.";
            alert(msg);
        } catch (e) {
            alert("ReActor Face Cards: " + e);
        } finally {
            btn.classList.remove("rfc-busy");
        }
    };
})();
