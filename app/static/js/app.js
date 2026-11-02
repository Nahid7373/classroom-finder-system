(function () {
    function markDecorativeIcons() {
        document.querySelectorAll(".bi:not([aria-label])").forEach(function (icon) {
            icon.setAttribute("aria-hidden", "true");
        });
    }

    function showSubmittingState(form, submitter) {
        if (form.dataset.submitting === "true" || form.target === "_blank") {
            return;
        }

        var controls = Array.from(
            form.querySelectorAll(
                'button[type="submit"], button:not([type]), input[type="submit"]'
            )
        );
        var activeSubmitter = submitter || controls.find(function (control) {
            return !control.disabled;
        });

        if (!activeSubmitter || activeSubmitter.disabled) {
            return;
        }

        form.dataset.submitting = "true";
        form.setAttribute("aria-busy", "true");

        var loadingText = activeSubmitter.getAttribute("data-loading-text") ||
            (form.method.toLowerCase() === "get" ? "Searching..." : "Saving...");

        controls.forEach(function (control) {
            control.disabled = true;
        });

        if (activeSubmitter instanceof HTMLInputElement) {
            activeSubmitter.dataset.originalValue = activeSubmitter.value;
            activeSubmitter.value = loadingText;

            var spinner = document.createElement("span");
            spinner.className = "spinner-border spinner-border-sm me-2";
            spinner.setAttribute("aria-hidden", "true");
            activeSubmitter.insertAdjacentElement("beforebegin", spinner);

            var status = document.createElement("span");
            status.className = "visually-hidden";
            status.setAttribute("role", "status");
            status.setAttribute("aria-live", "polite");
            status.textContent = loadingText;
            activeSubmitter.insertAdjacentElement("afterend", status);
        } else {
            activeSubmitter.dataset.originalContent = activeSubmitter.innerHTML;

            var status = document.createElement("span");
            status.className = "d-inline-flex align-items-center";
            status.setAttribute("role", "status");
            status.setAttribute("aria-live", "polite");

            var spinner = document.createElement("span");
            spinner.className = "spinner-border spinner-border-sm me-2";
            spinner.setAttribute("aria-hidden", "true");

            var label = document.createElement("span");
            label.textContent = loadingText;

            status.append(spinner, label);
            activeSubmitter.replaceChildren(status);
        }
    }

    function enableFlashDismissal() {
        document.querySelectorAll('.alert[data-auto-dismiss="true"]').forEach(function (alert) {
            window.setTimeout(function () {
                if (!alert.isConnected) {
                    return;
                }

                if (window.bootstrap && window.bootstrap.Alert) {
                    window.bootstrap.Alert.getOrCreateInstance(alert).close();
                } else {
                    alert.remove();
                }
            }, 6000);
        });
    }

    function enableThemeToggle() {
        var toggle = document.getElementById("themeToggle");
        var themeColor = document.querySelector('meta[name="theme-color"]');
        var mediaQuery = window.matchMedia
            ? window.matchMedia("(prefers-color-scheme: dark)")
            : null;
        var hasUserChoice = false;

        if (!toggle) {
            return;
        }

        function updateToggle(theme) {
            var darkMode = theme === "dark";
            toggle.setAttribute("aria-pressed", String(darkMode));
            toggle.setAttribute(
                "aria-label",
                darkMode ? "Switch to light mode" : "Switch to dark mode"
            );
            toggle.querySelector("i").className = darkMode
                ? "bi bi-sun"
                : "bi bi-moon-stars";
            toggle.querySelector("span").textContent = darkMode
                ? "Light mode"
                : "Dark mode";
            if (themeColor) {
                themeColor.content = darkMode ? "#0a0a0b" : "#111827";
            }
        }

        var currentTheme = document.documentElement.getAttribute(
            "data-bs-theme"
        ) === "dark" ? "dark" : "light";
        try {
            var storedTheme = window.localStorage.getItem(
                "classroom-finder-theme"
            );
            hasUserChoice = storedTheme === "light" || storedTheme === "dark";
        } catch (error) {
            hasUserChoice = false;
        }
        updateToggle(currentTheme);

        if (mediaQuery) {
            var updateFromSystem = function (event) {
                if (!hasUserChoice) {
                    currentTheme = event.matches ? "dark" : "light";
                    document.documentElement.setAttribute(
                        "data-bs-theme",
                        currentTheme
                    );
                    updateToggle(currentTheme);
                }
            };
            if (mediaQuery.addEventListener) {
                mediaQuery.addEventListener("change", updateFromSystem);
            } else if (mediaQuery.addListener) {
                mediaQuery.addListener(updateFromSystem);
            }
        }

        toggle.addEventListener("click", function () {
            currentTheme = currentTheme === "dark" ? "light" : "dark";
            hasUserChoice = true;
            document.documentElement.setAttribute(
                "data-bs-theme",
                currentTheme
            );
            updateToggle(currentTheme);

            try {
                window.localStorage.setItem(
                    "classroom-finder-theme",
                    currentTheme
                );
            } catch (error) {
                // Keep the current choice for this page when storage is unavailable.
            }
        });
    }

    function enablePasswordToggles() {
        document.querySelectorAll("[data-password-target]").forEach(function (toggle) {
            toggle.addEventListener("click", function () {
                var input = document.getElementById(
                    toggle.dataset.passwordTarget
                );
                if (!input) {
                    return;
                }

                var revealPassword = input.type === "password";
                input.type = revealPassword ? "text" : "password";
                toggle.setAttribute("aria-pressed", String(revealPassword));
                toggle.setAttribute(
                    "aria-label",
                    revealPassword ? "Hide password" : "Show password"
                );
                toggle.textContent = revealPassword ? "Hide" : "Show";
            });
        });
    }

    function enableConfirmationDialogs() {
        var modalElement = document.getElementById("confirmActionModal");
        var messageElement = document.getElementById("confirmActionMessage");
        var confirmButton = document.getElementById("confirmActionSubmit");

        if (!modalElement || !messageElement || !confirmButton) {
            return;
        }

        var pendingSubmission = null;
        var modal = window.bootstrap && window.bootstrap.Modal
            ? window.bootstrap.Modal.getOrCreateInstance(modalElement)
            : null;

        document.addEventListener("submit", function (event) {
            var form = event.target;
            if (!(form instanceof HTMLFormElement)) {
                return;
            }

            if (form.dataset.confirmed === "true") {
                delete form.dataset.confirmed;
                return;
            }

            var confirmationMessage = form.dataset.confirmMessage;
            if (!confirmationMessage) {
                return;
            }

            event.preventDefault();
            event.stopImmediatePropagation();

            if (!modal) {
                if (window.confirm(confirmationMessage)) {
                    form.dataset.confirmed = "true";
                    if (event.submitter) {
                        form.requestSubmit(event.submitter);
                    } else {
                        form.requestSubmit();
                    }
                }
                return;
            }

            pendingSubmission = {
                form: form,
                submitter: event.submitter
            };
            messageElement.textContent = confirmationMessage;
            modal.show();
        }, true);

        confirmButton.addEventListener("click", function () {
            if (!pendingSubmission) {
                return;
            }

            var submission = pendingSubmission;
            pendingSubmission = null;
            submission.form.dataset.confirmed = "true";
            modal.hide();
            if (submission.submitter) {
                submission.form.requestSubmit(submission.submitter);
            } else {
                submission.form.requestSubmit();
            }
        });

        modalElement.addEventListener("hidden.bs.modal", function () {
            pendingSubmission = null;
        });
    }

    function enableTableSearch() {
        document.querySelectorAll("[data-table-filter]").forEach(function (input) {
            var table = document.getElementById(input.dataset.tableFilter);
            if (!table) {
                return;
            }

            var status = document.getElementById(input.id + "Status");
            var rows = Array.from(table.querySelectorAll("tbody tr"));
            var noResultsRow = document.createElement("tr");
            var noResultsCell = document.createElement("td");
            noResultsRow.className = "table-search-empty";
            noResultsRow.hidden = true;
            noResultsCell.colSpan = Math.max(
                1,
                table.querySelectorAll("thead th").length
            );
            noResultsCell.className = "text-center text-muted py-4";
            noResultsCell.textContent = "No matching rows.";
            noResultsRow.appendChild(noResultsCell);
            if (table.tBodies.length) {
                table.tBodies[0].appendChild(noResultsRow);
            }

            input.addEventListener("input", function () {
                var query = input.value.trim().toLocaleLowerCase();
                var visibleCount = 0;

                rows.forEach(function (row) {
                    var matches = row.textContent
                        .toLocaleLowerCase()
                        .includes(query);
                    row.hidden = !matches;
                    if (matches) {
                        visibleCount += 1;
                    }
                });

                if (status) {
                    status.textContent = query
                        ? visibleCount + " matching rows"
                        : "";
                }
                noResultsRow.hidden = !query || visibleCount > 0;
            });
        });
    }

    document.addEventListener("submit", function (event) {
        if (!event.defaultPrevented) {
            showSubmittingState(event.target, event.submitter);
        }
    });

    markDecorativeIcons();
    enableFlashDismissal();
    enableThemeToggle();
    enablePasswordToggles();
    enableConfirmationDialogs();
    enableTableSearch();
})();
