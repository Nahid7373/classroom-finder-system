(function () {
    "use strict";

    var settings = document.getElementById("notificationSettings");
    if (!settings) {
        return;
    }

    var enableButton = document.getElementById("enableClassReminders");
    var disableButton = document.getElementById("disableClassReminders");
    var status = document.getElementById("notificationStatus");
    var preferenceSelect = document.getElementById("lead_minutes");

    function showStatus(message, isError) {
        status.textContent = message;
        status.classList.toggle("text-danger", Boolean(isError));
        status.classList.toggle("text-muted", !isError);
    }

    function decodeApplicationKey(value) {
        var padding = "=".repeat((4 - value.length % 4) % 4);
        var decoded = window.atob(
            (value + padding).replace(/-/g, "+").replace(/_/g, "/")
        );
        var bytes = new Uint8Array(decoded.length);
        for (var index = 0; index < decoded.length; index += 1) {
            bytes[index] = decoded.charCodeAt(index);
        }
        return bytes;
    }

    function waitForActivation(registration) {
        if (registration.active) {
            return Promise.resolve(registration);
        }

        return new Promise(function (resolve, reject) {
            var worker = registration.installing || registration.waiting;
            if (!worker) {
                reject(new Error("The notification worker could not start."));
                return;
            }

            var timeout = window.setTimeout(function () {
                reject(new Error("The notification worker did not start."));
            }, 10000);

            worker.addEventListener("statechange", function () {
                if (worker.state === "activated") {
                    window.clearTimeout(timeout);
                    resolve(registration);
                } else if (worker.state === "redundant") {
                    window.clearTimeout(timeout);
                    reject(new Error("The notification worker could not start."));
                }
            });
            if (worker.state === "activated") {
                window.clearTimeout(timeout);
                resolve(registration);
            }
        });
    }

    async function postJson(url, payload) {
        var response = await fetch(url, {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": settings.dataset.csrfToken
            },
            body: JSON.stringify(payload)
        });
        var result = {};
        try {
            result = await response.json();
        } catch (error) {
            if (response.ok) {
                throw error;
            }
        }
        if (!response.ok) {
            throw new Error(
                result.error || "Please sign in again, then try once more."
            );
        }
        return result;
    }

    enableButton.addEventListener("click", async function () {
        enableButton.disabled = true;
        showStatus("Setting up reminders...", false);

        try {
            if (!window.isSecureContext) {
                throw new Error(
                    "Browser reminders need HTTPS, or localhost during development."
                );
            }
            if (
                !("Notification" in window) ||
                !("serviceWorker" in navigator) ||
                !("PushManager" in window)
            ) {
                throw new Error(
                    "This browser does not support push notifications."
                );
            }

            var permission = await Notification.requestPermission();
            if (permission !== "granted") {
                throw new Error(
                    "Allow notifications in your browser settings to continue."
                );
            }

            var registration = await navigator.serviceWorker.register(
                settings.dataset.serviceWorkerUrl
            );
            await waitForActivation(registration);

            var subscription = await registration.pushManager.getSubscription();
            if (!subscription) {
                subscription = await registration.pushManager.subscribe({
                    userVisibleOnly: true,
                    applicationServerKey: decodeApplicationKey(
                        settings.dataset.vapidPublicKey
                    )
                });
            }

            await postJson(settings.dataset.subscribeUrl, {
                subscription: subscription.toJSON(),
                lead_minutes: Number(preferenceSelect.value)
            });
            window.location.reload();
        } catch (error) {
            showStatus(error.message, true);
            enableButton.disabled = false;
        }
    });

    disableButton.addEventListener("click", async function () {
        disableButton.disabled = true;
        showStatus("Turning off reminders...", false);

        try {
            await postJson(settings.dataset.disableUrl, {});
            if ("serviceWorker" in navigator) {
                var registration =
                    await navigator.serviceWorker.getRegistration(
                        settings.dataset.serviceWorkerUrl
                    );
                if (registration && registration.pushManager) {
                    var subscription =
                        await registration.pushManager.getSubscription();
                    if (subscription) {
                        await subscription.unsubscribe();
                    }
                }
            }
            window.location.reload();
        } catch (error) {
            showStatus(
                "Reminders are off for your account. You can also change this browser's permission in its settings.",
                true
            );
            window.setTimeout(function () {
                window.location.reload();
            }, 2000);
        }
    });
})();
