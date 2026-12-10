// -*- coding: utf-8 -*-
// FILENAME: ez_cinematrix_about_badges.js
// DESCRIPTION: Registers EZ Cinematrix Suite + installed local model versions
// directly into ComfyUI Settings -> About (`aboutPageBadges`), similar to DaSiWa Nodes.

import { app } from "../../scripts/app.js";
import { api } from "../../scripts/api.js";

const EZ_ABOUT_FALLBACK_BADGES = [
    {
        label: "EZ Cinematrix Suite v3.5 PRO",
        url: "https://github.com/ezcinematrix/ez-cinematrix-studio",
        icon: "icon-[lucide--clapperboard]"
    }
];

async function fetchEzInstalledAboutBadges() {
    const endpoints = ["/ez_cinematrix/about_versions", "/api/ez_cinematrix/about_versions"];
    for (const ep of endpoints) {
        try {
            const resp = api && typeof api.fetchApi === "function"
                ? await api.fetchApi(ep)
                : await fetch(ep);
            if (!resp || !resp.ok) continue;
            const data = await resp.json();
            if (data && Array.isArray(data.badges) && data.badges.length > 0) {
                return data.badges
                    .filter(b => b && typeof b.label === "string" && b.label.trim().length > 0)
                    .map(b => ({
                        label: String(b.label).trim(),
                        url: String(b.url || "https://github.com/ezcinematrix/ez-cinematrix-studio"),
                        icon: String(b.icon || "icon-[lucide--cpu]")
                    }));
            }
        } catch (_err) {
            // Try next endpoint or fall back cleanly
        }
    }
    return EZ_ABOUT_FALLBACK_BADGES;
}

const ezAboutBadges = [...EZ_ABOUT_FALLBACK_BADGES];

app.registerExtension({
    name: "EZ.Cinematrix.AboutModelVersions",
    aboutPageBadges: ezAboutBadges,
    async setup() {
        try {
            const liveBadges = await fetchEzInstalledAboutBadges();
            if (Array.isArray(liveBadges) && liveBadges.length > 0) {
                ezAboutBadges.splice(0, ezAboutBadges.length, ...liveBadges);
                // Sync with ComfyUI About store if already initialized
                if (app && app.extensionManager && app.extensionManager.aboutPanel && typeof app.extensionManager.aboutPanel.refresh === "function") {
                    app.extensionManager.aboutPanel.refresh();
                }
            }
        } catch (_err) {
            // Fallback badge stays registered
        }
    }
});
