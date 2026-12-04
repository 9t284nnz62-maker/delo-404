document.addEventListener("DOMContentLoaded", () => {
    const tabs = Array.from(document.querySelectorAll("[data-tab]"));
    const panels = Array.from(document.querySelectorAll("[data-panel]"));

    // Переключение разделов дела
    function activateTab(name) {
        const exists = panels.some(
            panel => panel.dataset.panel === name
        );

        if (!exists) return false;

        tabs.forEach(tab => {
            const active = tab.dataset.tab === name;

            tab.classList.toggle("active", active);
            tab.setAttribute("aria-selected", String(active));
            tab.tabIndex = active ? 0 : -1;
        });

        panels.forEach(panel => {
            const active = panel.dataset.panel === name;

            panel.classList.toggle("active", active);
            panel.hidden = !active;
        });

        return true;
    }

    tabs.forEach((tab, index) => {
        tab.addEventListener("click", () => {
            activateTab(tab.dataset.tab);

            const address = new URL(window.location.href);
            address.searchParams.set("tab", tab.dataset.tab);
            address.hash = "";

            window.history.replaceState(null, "", address);
        });

        // Переключение вкладок стрелками клавиатуры
        tab.addEventListener("keydown", event => {
            let nextIndex;

            if (event.key === "ArrowRight") {
                nextIndex = (index + 1) % tabs.length;
            } else if (event.key === "ArrowLeft") {
                nextIndex = (index - 1 + tabs.length) % tabs.length;
            } else if (event.key === "Home") {
                nextIndex = 0;
            } else if (event.key === "End") {
                nextIndex = tabs.length - 1;
            } else {
                return;
            }

            event.preventDefault();
            tabs[nextIndex].click();
            tabs[nextIndex].focus();
        });
    });

    // Открываем нужный раздел после загрузки страницы
    const requestedTab = new URLSearchParams(
        window.location.search
    ).get("tab");

    if (!activateTab(requestedTab)) {
        activateTab("brief");
    }

    // Открытие и закрытие окон с документами
    let activeModal = null;
    let previousFocus = null;

    function closeModal() {
        if (!activeModal) return;

        activeModal.classList.remove("open");
        activeModal.setAttribute("aria-hidden", "true");
        document.body.classList.remove("modal-open");

        activeModal = null;

        if (previousFocus) {
            previousFocus.focus();
        }
    }

    document.querySelectorAll(".modal").forEach(modal => {
        modal.setAttribute("role", "dialog");
        modal.setAttribute("aria-modal", "true");
        modal.setAttribute("aria-hidden", "true");

        const title = modal.querySelector(".paper__title");

        if (title) {
            title.id = `${modal.id}-title`;
            modal.setAttribute("aria-labelledby", title.id);
        }

        // Закрытие по нажатию на фон вокруг документа
        modal.addEventListener("click", event => {
            if (event.target === modal) {
                closeModal();
            }
        });
    });

    document.querySelectorAll("[data-modal]").forEach(button => {
        button.addEventListener("click", () => {
            const modal = document.getElementById(
                button.dataset.modal
            );

            if (!modal) return;

            closeModal();
            previousFocus = button;
            activeModal = modal;

            modal.classList.add("open");
            modal.setAttribute("aria-hidden", "false");
            document.body.classList.add("modal-open");

            const closeButton = modal.querySelector("[data-close]");

            if (closeButton) {
                closeButton.focus();
            }
        });
    });

    document.querySelectorAll("[data-close]").forEach(button => {
        button.addEventListener("click", closeModal);
    });

    document.addEventListener("keydown", event => {
        if (!activeModal) return;

        if (event.key === "Escape") {
            event.preventDefault();
            closeModal();
            return;
        }

        // Удерживаем фокус внутри открытого документа
        if (event.key === "Tab") {
            const controls = Array.from(
                activeModal.querySelectorAll(
                    'button:not([disabled]), a[href], ' +
                    'input:not([disabled]), select:not([disabled]), ' +
                    'textarea:not([disabled]), [tabindex="0"]'
                )
            ).filter(element => element.getClientRects().length > 0);

            if (!controls.length) {
                event.preventDefault();
                return;
            }

            const first = controls[0];
            const last = controls[controls.length - 1];

            if (event.shiftKey && document.activeElement === first) {
                event.preventDefault();
                last.focus();
            } else if (
                !event.shiftKey &&
                document.activeElement === last
            ) {
                event.preventDefault();
                first.focus();
            }
        }
    });

    // Возвращаемся к карточке после отметки «изучено»
    const targetId = window.location.hash.slice(1);
    const target = targetId
        ? document.getElementById(targetId)
        : null;

    if (target && target.getClientRects().length > 0) {
        target.scrollIntoView({ block: "nearest" });
    }
});