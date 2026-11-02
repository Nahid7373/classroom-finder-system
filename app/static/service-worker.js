"use strict";

self.addEventListener("push", function (event) {
    var payload = {};
    if (event.data) {
        try {
            payload = event.data.json();
        } catch (error) {
            payload = { body: event.data.text() };
        }
    }

    var title = payload.title || "Class reminder";
    var options = {
        body: payload.body || "You have a scheduled class coming up.",
        icon: "/static/icons/app-icon.svg",
        data: { url: payload.url || "/" }
    };

    event.waitUntil(
        self.registration.showNotification(title, options)
    );
});

self.addEventListener("notificationclick", function (event) {
    event.notification.close();
    var target = new URL(
        event.notification.data.url || "/",
        self.location.origin
    );
    if (target.origin !== self.location.origin) {
        target = new URL("/", self.location.origin);
    }

    event.waitUntil(
        self.clients.matchAll({
            type: "window",
            includeUncontrolled: true
        }).then(function (clients) {
            for (var index = 0; index < clients.length; index += 1) {
                if (clients[index].url.startsWith(self.location.origin)) {
                    clients[index].navigate(target.href);
                    return clients[index].focus();
                }
            }
            return self.clients.openWindow(target.href);
        })
    );
});
