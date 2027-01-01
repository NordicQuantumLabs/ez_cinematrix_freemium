// EZ Cinematrix Core — Multi-Prompt & Scene Sequencer, Live [12] Audio Router & Pop-Out Studio Modal
import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";
import {
    ezEscHtml,
    getEzGraphNodesList,
    stripEzEditionSuffix,
    detectEzNodeEdition,
    buildViewUrl,
    forwardRightClickToNode,
} from "./ez_shared_state.js";
import {
    ezTr,
    EZ_ACTIVE_LOCALE,
} from "./ez_i18n_and_locales.js";
import {
    syncEzSwitchboardToGraph,
    mountEzSunoStudioHudWidget,
    EZ_SWITCHBOARD_GROUPS,
    hideRawCustomNegativeWidget,
} from "./ez_studio_huds.js";

const _mpBi = (en, sv) => (EZ_ACTIVE_LOCALE === "SV" ? sv : en);

export const EZ_MULTI_PROMPT_RUNNER_STATE = {
    running: false,
    abortRequested: false,
    activeProjectId: "",
    activeSceneIndex: 0,
    totalScenes: 0,
    cachedRefpacks: ["Follow [13]", "None"],
    refpacksLoaded: false,
    cachedAudioLoops: ["Follow [12]", "None"],
    audioLoopsLoaded: false,
};

export const EZ_MP_TOP_SCENE_RE = /^\s*(?:\[\s*(?:scene|scen|akt|act)\s*\d+\s*\](?:\s*[:\-])?|(?:scene|scen|akt|act)\s*\d+\s*[:\-])/gim;
export const EZ_MP_NESTED_SHOT_RE = /^\s*(?:\[\s*shot\s*\d+\s*\](?:\s*[:\-])?|shot\s*\d+\s*[:\-])/gim;
export const EZ_MP_LOCATION_CUE_RE = /\b(street|road|sidewalk|car|vehicle|taxi|cab|stairwell|stairs|staircase|landing|hallway|corridor|apartment|bedroom|bathroom|shower|kitchen|living\s+room|window|doorway|building|outside|rain(?:-slicked|-streaked)?|drizzle|streetlight|tail-?light|table\s+lamp|plaster\s+wall|bar|cafe|forest|beach|rooftop|office|alley|train|station|lobby|elevator|club|park|hotel|gata(?:n)?|gränd(?:en)?|bil(?:en)?|trapphus(?:et)?|trappa(?:n)?|lägenhet(?:en)?|hall(?:en)?|kök(?:et)?|sovrum(?:met)?|badrum(?:met)?|dusch(?:en)?|vardagsrum(?:met)?|kontor(?:et)?|klubb(?:en)?|strand(?:en)?|skog(?:en)?|hotell(?:et)?|fönster|dörr(?:en)?|regn(?:et)?|gatlykta)\b/gi;
export const EZ_MP_FRAMING_LOCK_RE = /(?:captured\s+in\s+a\s+tight|tight,?\s*artistic\s+crop|does\s+not\s+fully\s+fit|top\s+of\s+(?:her|his|their)\s+head|curve\s+of\s+(?:her|his|their)\s+chin|extend\s+beyond\s+the\s+edges|fragmented\s+composition|slight\s+dutch\s+angle|subtle\s+disorientation|fine\s+art\s+digital\s+portraiture|reminiscent\s+of\s+fine\s+art|composition\s+emphasizes|charged,?\s*magnetic\s+pull|ethereal,?\s*captivating|almost\s+obsidian\s+background)/i;
export const EZ_MP_DIALOGUE_CUE_RE = /(?:<d>[\s\S]{1,400}<\/d>|["“”«»„「『][^"“”«»„「』\n]{2,}["“”«»”」』]|\b(?:whispers?|whispered|murmurs?|murmured|asks?|asked|says?|said|speaks?|spoke|replies?|replied|answers?|answered|shouts?|shouted|cries?|cried|mumbles?|mumbled|mutters?|muttered|dialogue|monologue|dialog|narrat(?:es?|ing|ion)|viskar|viskade|säger|sa|sade|frågar|frågade|talar|talade|pratar|pratade|svarar|svarade|mumlar|mumlade|ropar|ropade|skriker|skrek)\b)/i;
const EZ_MP_QUOTED_DIALOGUE_RE = /"([^"\n]{2,260})"|“([^“”\n]{2,260})”|”([^“”\n]{2,260})”|«([^«»\n]{2,260})»|„([^„“”\n]{2,260})[“”]|「([^「」\n]{2,260})」|『([^『』\n]{2,260})』/g;
const EZ_MP_SIGNAGE_GUARD_RE = /\b(?:neon(?:\s+sign)?|sign(?:age|board)?|billboard|banner|poster|placard|marquee|t-?shirt|shirt|hoodie|jacket|cap|hat|tattoo|graffiti|screen|monitor|display|hud|logo|badge|emblem|label(?:ed|led)?|engraved|inscribed|printed|stamped|embossed|stenciled|written|reads?|reading|titled|entitled|called|named|phrase|word|lettering|text(?:en)?|skylt(?:en)?|tryck(?:t)?|graverad|stod\s+det|står\s+det)\b/i;
const EZ_MP_SPEECH_PRE_RE = /\b(?:says?|said|saying|speaks?|spoke|speaking|whispers?|whispered|whispering|murmurs?|murmured|murmuring|mutters?|muttered|muttering|utters?|uttered|asks?|asked|asking|replies?|replied|replying|answers?|answered|answering|tells?|told|telling|calls?|called|calling|shouts?|shouted|shouting|yells?|yelled|yelling|screams?|screamed|screaming|cries?|cried|exclaims?|exclaimed|sighs?|sighed|mumbles?|mumbled|breathes?|breathed|adds?|added|continues?|continued|sa|sade|säger|säga|viskar|viskade|mumlar|mumlade|frågar|frågade|svarar|svarade|ropar|ropade|skriker|skrek|talar|talade|pratar|pratade|berättar|berättade|suckar|suckade|tillägger|tillade|utbrister|utbrast|väser|väste)\b/i;
const EZ_MP_SPEECH_POST_RE = /^\s*(?:[,;—\-–]\s*)?(?:(?:she|he|they|i|we|hon|han|de|jag|<Subject\s*\d+>|<Character\s*\d+>|[A-ZÅÄÖ][a-zåäö]{1,18})\s+)?(?:softly\s+|quietly\s+|gently\s+|faintly\s+|slowly\s+|tyst\s+|sakta\s+|lågt\s+)?(?:says?|said|speaks?|spoke|whispers?|whispered|murmurs?|murmured|mutters?|muttered|asks?|asked|replies?|replied|answers?|answered|tells?|told|calls?|called|shouts?|shouted|yells?|yelled|screams?|screamed|cries?|cried|exclaims?|exclaimed|sa|sade|säger|viskar|viskade|mumlar|mumlade|frågar|frågade|svarar|svarade|ropar|ropade|skriker|skrek|talar|talade|pratar|pratade|suckar|suckade|tillade|utbrast)\b/i;

export const EZ_MP_CHARACTER_TAG_RE = /<\s*(?:main[_\s-]*subject|character|char|karakt(?:ä|a)r|subject)\s*(\d+)\s*>/gi;

export function ezMpExtractCharactersFromPrompt(promptText, isFree = false) {
    const txt = String(promptText || "");
    const nums = [];
    const labels = {};
    let m;
    const re = new RegExp(EZ_MP_CHARACTER_TAG_RE.source, "gi");
    while ((m = re.exec(txt)) !== null) {
        const n = Math.max(1, Math.min(16, parseInt(m[1], 10) || 1));
        if (!nums.includes(n)) nums.push(n);
        const cid = `char_${n}`;
        if (!labels[cid]) labels[cid] = `Character ${n}`;
    }
    let capped = false;
    let active = [];
    if (nums.length === 0) {
        const hasHuman = /\b(?:woman|man|girl|boy|person|character|protagonist|hero|heroine|she|he|her|his|face|eyes|portrait|speaking|speaks|walks|stands|sits|dancer|singer|warrior|detective|kvinn|mannen|flicka|pojke|karaktär|hon|han)\b/i.test(txt);
        active = (hasHuman || !txt.trim()) ? ["char_1"] : [];
        if (active.length) labels.char_1 = "Character 1";
    } else {
        nums.sort((a, b) => a - b);
        if (isFree && (nums.length > 1 || nums.some(n => n > 1))) {
            capped = true;
            active = ["char_1"];
            labels.char_1 = labels.char_1 || "Character 1";
        } else {
            active = nums.map(n => `char_${n}`);
        }
    }
    return {
        active_characters: active,
        primary_character_id: active.length > 0 ? active[0] : "",
        labels,
        freemium_capped: capped,
        freemium_multi_char_capped: capped,
    };
}

export function ezResolveSceneCastIds(sc, bankObj = null, isFree = false) {
    const promptTxt = String((sc && sc.prompt) || "");
    const tagMeta = ezMpExtractCharactersFromPrompt(promptTxt, Boolean(isFree));
    const explicitTagIds = [];
    let tm;
    const tagRe = new RegExp(EZ_MP_CHARACTER_TAG_RE.source, "gi");
    while ((tm = tagRe.exec(promptTxt)) !== null) {
        const n = Math.max(1, Math.min(16, parseInt(tm[1], 10) || 1));
        const cid = `char_${n}`;
        if (!explicitTagIds.includes(cid)) explicitTagIds.push(cid);
    }
    const sortCharIds = (arr) => {
        const seen = new Set();
        const out = [];
        for (const raw of arr) {
            const c = String(raw || "").trim().toLowerCase();
            if (!/^char_\d+$/.test(c) || seen.has(c)) continue;
            seen.add(c);
            out.push(c);
        }
        out.sort((a, b) => (parseInt(a.replace(/^char_/, ""), 10) || 1) - (parseInt(b.replace(/^char_/, ""), 10) || 1));
        return out;
    };
    const hasExplicitSel = Boolean(sc && Array.isArray(sc.selected_characters));
    if (isFree) {
        if (hasExplicitSel) {
            const cleanedFree = sortCharIds(sc.selected_characters);
            return cleanedFree.length > 0 ? ["char_1"] : [];
        }
        return tagMeta.active_characters && tagMeta.active_characters.length > 0 ? ["char_1"] : [];
    }
    if (hasExplicitSel) {
        const merged = [];
        for (const raw of sc.selected_characters) {
            const cid = String(raw || "").trim().toLowerCase();
            if (!/^char_\d+$/.test(cid)) continue;
            if (bankObj && typeof bankObj === "object" && cid !== "char_1" && !bankObj[cid] && !explicitTagIds.includes(cid)) {
                continue;
            }
            merged.push(cid);
        }
        for (const tid of explicitTagIds) {
            if (!merged.includes(tid)) merged.push(tid);
        }
        return sortCharIds(merged);
    }
    if (explicitTagIds.length > 0) {
        return sortCharIds(explicitTagIds);
    }
    if (tagMeta.active_characters && tagMeta.active_characters.length > 0) {
        return sortCharIds(tagMeta.active_characters);
    }
    const prim = String((sc && sc.primary_character_id) || "").trim().toLowerCase();
    if (/^char_\d+$/.test(prim)) {
        if (!bankObj || prim === "char_1" || bankObj[prim]) return [prim];
    }
    return [];
}

export function ezMpDetectDialogueLang(sample, fallback = "English") {
    const txt = String(sample || "").trim();
    if (!txt) return fallback;
    if (/[\u3040-\u30ff]/.test(txt)) return "Japanese";
    if (/[\u4e00-\u9fff]/.test(txt)) return "Chinese";
    if (/[\uac00-\ud7af]/.test(txt)) return "Korean";
    const enScore = (txt.match(/\b(?:i|i'm|i've|i'll|you|you're|your|we|they|he|she|it|the|and|but|that|this|with|from|don't|can't|miss|love|sorry|please|stay|wait|never|always|is|are|was|were|not|for|of|to|in|my|me|what|when|where|why|how)\b/gi) || []).length;
    const svScore = (/[åÅ]/.test(txt) ? 2 : 0) + (txt.match(/\b(?:jag|du|hon|han|vi|ni|mig|dig|oss|och|att|inte|vill|kan|ska|det|är|var|har|här|där|kommer|kom|gå|från|med|för|som|när|hör|viskar|viskade|säger|sa|sade|frågar|varför|eller|men|mitt|mina|ditt|dina|saknar|älskar|förlåt|hej|snälla|stanna|vänta|aldrig|alltid|bara|tack|nej|nu|kvar|igen|bort|känns|händer|tänker|hjärta)\b/gi) || []).length;
    const deScore = (/[ß]/.test(txt) ? 2 : 0) + (/[üÜ]/.test(txt) ? 1 : 0) + (txt.match(/\b(?:ich|du|er|sie|wir|mich|dich|und|nicht|ist|sind|das|der|die|ein|eine|mit|für|vermisse|liebe|bitte|nein)\b/gi) || []).length;
    const frScore = (/[œæçŒÆÇ]/.test(txt) ? 2 : 0) + (/[éèêëàùûîïÉÈÊËÀÙÛÎÏ]/.test(txt) ? 1 : 0) + (txt.match(/\b(?:je|tu|il|elle|nous|vous|est|sont|pas|dans|avec|pour|une|des|les|mais|mon|ton|manques|aime)\b/gi) || []).length;
    const esScore = (/[¿¡ñÑ]/.test(txt) ? 2 : 0) + (/[áíóúÁÍÓÚ]/.test(txt) ? 1 : 0) + (txt.match(/\b(?:yo|tú|él|ella|está|son|con|por|para|una|los|las|pero|hola|extraño|amo)\b/gi) || []).length;
    const cands = [["Swedish", svScore], ["German", deScore], ["French", frScore], ["Spanish", esScore]];
    cands.sort((a, b) => b[1] - a[1]);
    if (cands[0][1] > 0 && cands[0][1] > enScore) return cands[0][0];
    if (cands[0][1] === 0 && enScore === 0) {
        if (/[ßüÜ]/.test(txt)) return "German";
        if (/[åäöÅÄÖ]/.test(txt)) return "Swedish";
        if (/[¿¡ñÑáíóúÁÍÓÚ]/.test(txt)) return "Spanish";
        if (/[œæçŒÆÇéèêëàùûîïÉÈÊËÀÙÛÎÏ]/.test(txt)) return "French";
        if (fallback && fallback !== "English") return fallback;
    }
    return "English";
}

export function ezMpAutoWrapQuotedDialogueTags(text) {
    const raw = String(text || "");
    if (!raw) return raw;
    EZ_MP_QUOTED_DIALOGUE_RE.lastIndex = 0;
    if (!EZ_MP_QUOTED_DIALOGUE_RE.test(raw)) return raw;
    const fallbackLang = ezMpDetectDialogueLang(raw, "English");
    const parts = raw.split(/(<d>[\s\S]*?<\/d>)/gi);
    return parts.map((part, idxP) => {
        if (idxP % 2 === 1) return part;
        const re = new RegExp(EZ_MP_QUOTED_DIALOGUE_RE.source, "g");
        return part.replace(re, (fullMatch, g1, g2, g3, g4, g5, g6, g7, offset) => {
            const inner = String(g1 ?? g2 ?? g3 ?? g4 ?? g5 ?? g6 ?? g7 ?? "").trim();
            if (inner.length < 2) return fullMatch;
            if (/^[\[{<]/.test(inner) || inner.includes("://") || inner.includes("=")) return fullMatch;
            const beforeFull = part.slice(Math.max(0, offset - 56), offset);
            const beforeParts = beforeFull.split(/[\n.!?]/);
            const beforeClause = beforeParts[beforeParts.length - 1] || "";
            const afterCtx = part.slice(offset + fullMatch.length, Math.min(part.length, offset + fullMatch.length + 56));
            if (EZ_MP_SIGNAGE_GUARD_RE.test(beforeClause.slice(-44))) return fullMatch;
            const hasPreVerb = EZ_MP_SPEECH_PRE_RE.test(beforeClause);
            const hasSpeakerColon = /(?:^|[\n.!?]\s*)(?:<Subject\s*\d+>|[A-ZÅÄÖ][A-Za-zÅÄÖåäö0-9_\- ]{0,22})\s*:\s*$/.test(beforeFull);
            const hasPostVerb = EZ_MP_SPEECH_POST_RE.test(afterCtx);
            const words = inner.match(/[A-Za-zÅÄÖåäöÀ-ÿ0-9'\-]+/g) || [];
            const isAllCapsSign = words.length <= 4 && /[A-Za-zÅÄÖåäö]/.test(inner) && inner === inner.toUpperCase() && !/[!?]/.test(inner);
            if (isAllCapsSign && !(hasPreVerb || hasPostVerb || hasSpeakerColon)) return fullMatch;
            const looksLikeUtterance = words.length >= 2 || /[!?…]$|\.\.\.$/.test(inner);
            if (!(hasPreVerb || hasSpeakerColon || hasPostVerb || looksLikeUtterance)) return fullMatch;
            const qLang = ezMpDetectDialogueLang(inner, fallbackLang);
            return `<d>[${qLang}] "${inner}"</d>`;
        });
    }).join("");
}
const EZ_MP_STOPWORDS = new Set([
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "with", "and", "or", "as", "by",
    "is", "are", "her", "his", "their", "she", "he", "they", "from", "into", "that", "this",
    "same", "very", "just", "almost", "subtle", "soft",
]);

function ezMpNormTokenSet(text) {
    const out = new Set();
    const toks = String(text || "").toLowerCase().match(/[a-zåäö0-9]+/g) || [];
    for (const t of toks) {
        if (t.length > 2 && !EZ_MP_STOPWORDS.has(t)) out.add(t);
    }
    return out;
}

function ezMpJaccard(aSet, bSet) {
    if (!aSet || !bSet || aSet.size === 0 || bSet.size === 0) return 0;
    let inter = 0;
    for (const v of aSet) { if (bSet.has(v)) inter++; }
    const union = aSet.size + bSet.size - inter;
    return union > 0 ? inter / union : 0;
}

function ezMpSplitSentences(text) {
    const flat = String(text || "").replace(/\s+/g, " ").trim();
    if (!flat) return [];
    return flat.split(/(?<=[.!?])\s+/).map(s => s.trim()).filter(Boolean);
}

function ezMpExtractLocationTokens(text) {
    const seen = [];
    const s = String(text || "");
    const re = new RegExp(EZ_MP_LOCATION_CUE_RE.source, "gi");
    let m;
    while ((m = re.exec(s)) !== null) {
        let tok = m[1].toLowerCase().replace(/\s+/g, " ").trim();
        if (tok.startsWith("rain")) tok = "rain";
        else if (tok === "stairs" || tok === "staircase") tok = "stairwell";
        else if (tok === "taxi" || tok === "cab" || tok === "vehicle") tok = "car";
        else if (tok === "tail-light" || tok === "taillight") tok = "tail-light";
        if (tok && !seen.includes(tok)) seen.push(tok);
    }
    return seen;
}

function ezMpExtractCharacterAnchor(scene1Pre) {
    const txt = String(scene1Pre || "").replace(/\s+/g, " ").trim();
    if (!txt) return "";
    const traits = [];
    const mSubj = txt.match(/\b(?:portrait\s+of\s+(?:a|an|the)\s+(?:same\s+)?)((?:young|old|middle-aged|\d+-year-old)\s+[a-z\-]+\s+(?:woman|man|girl|boy|person)|(?:woman|man|girl|boy))/i);
    if (mSubj) traits.push(mSubj[1].trim());
    const pats = [
        /\b((?:piercing\s+)?(?:icy\s+)?(?:blue|green|brown|hazel|amber|grey|gray|dark)\s+eyes)\b/i,
        /\b((?:sharp,?\s*)?(?:dramatic\s+)?(?:black\s+)?winged\s+eyeliner)\b/i,
        /\b((?:soft\s+)?freckles(?:\s+across\s+the\s+bridge\s+of\s+(?:her|his)\s+nose)?)\b/i,
        /\b((?:small\s+)?(?:gold|silver)\s+(?:hoop\s+)?septum\s+ring)\b/i,
        /\b((?:dark|blonde|red|brown|black|silver),?\s*(?:wispy\s+)?(?:bangs|hair))\b/i,
    ];
    for (const pat of pats) {
        const m = txt.match(pat);
        if (m) {
            let val = m[1].replace(/\s+/g, " ").replace(/^[\s,.]+|[\s,.]+$/g, "");
            if (val && /^[A-Z]/.test(val) && !/^(?:Swedish|Norwegian|Danish|Finnish|Japanese|Korean|American|British|French|Italian|German)\b/.test(val)) {
                val = val.toLowerCase();
            }
            if (val && !traits.some(t => t.toLowerCase() === val.toLowerCase())) traits.push(val);
        }
    }
    if (traits.length > 0) return traits.slice(0, 6).join(", ");
    for (const sent of ezMpSplitSentences(txt)) {
        if (!EZ_MP_FRAMING_LOCK_RE.test(sent)) {
            return sent.split(/\s+/).slice(0, 24).join(" ").replace(/[\s,;:]+$/, "");
        }
    }
    return "";
}

function ezMpDeduplicateScenePreamble(preamble, refSents, refClauses, charAnchor, refLocs) {
    const sents = ezMpSplitSentences(preamble);
    if (sents.length === 0 || refSents.length === 0) return { text: String(preamble || "").trim(), deduped: false };
    const baseLocs = refLocs || new Set();
    const keptParts = [];
    let deduped = false;
    for (const sent of sents) {
        const sToks = ezMpNormTokenSet(sent);
        const sentNewLocs = ezMpExtractLocationTokens(sent).filter(t => !baseLocs.has(t));
        let maxSentSim = 0;
        for (const rs of refSents) { const sim = ezMpJaccard(sToks, rs); if (sim > maxSentSim) maxSentSim = sim; }
        if (maxSentSim >= 0.72 && sentNewLocs.length === 0) {
            deduped = true;
            continue;
        }
        if (maxSentSim >= 0.22 || EZ_MP_FRAMING_LOCK_RE.test(sent)) {
            const rawClauses = sent
                .split(/\s*(?:—|;|,(?=\s*(?:captured|where|creating|emphasizing|blending|cast\s+by|contrasting|highlighting|adding|framed|with\s+her|the\s+top)))\s*/i)
                .map(c => c.replace(/^[\s,;—-]+|[\s,;—-]+$/g, ""))
                .filter(Boolean);
            const keptClauses = [];
            for (const cl of rawClauses) {
                const clNewLocs = ezMpExtractLocationTokens(cl).filter(t => !baseLocs.has(t));
                if (EZ_MP_FRAMING_LOCK_RE.test(cl) && clNewLocs.length === 0) {
                    deduped = true;
                    continue;
                }
                let clClean = cl
                    .replace(/^(?:a\s+)?hyper-?realistic\s+close-?up\s+portrait\s+of\s+(?:the\s+same\s+|a\s+)?/i, "")
                    .replace(/^(?:the\s+lighting\s+is\s+soft\s+and\s+cinematic,?\s*)/i, "")
                    .replace(/^[\s,;—-]+|[\s,;—-]+$/g, "");
                if (clClean !== cl) deduped = true;
                if (!clClean) continue;
                const cToks = ezMpNormTokenSet(clClean);
                if (cToks.size === 0) continue;
                let maxClSim = 0;
                for (const rc of refClauses) { const sim = ezMpJaccard(cToks, rc); if (sim > maxClSim) maxClSim = sim; }
                if (maxClSim >= 0.58 && clNewLocs.length === 0) {
                    deduped = true;
                    continue;
                }
                if (cToks.size <= 2 && clNewLocs.length === 0) {
                    deduped = true;
                    continue;
                }
                keptClauses.push(clClean);
            }
            if (keptClauses.length > 0) {
                const cleanedClauses = keptClauses.map(kc => kc.replace(/\.+$/, "")).filter(kc => kc.replace(/[\s.]+/g, "").length > 0);
                if (cleanedClauses.length > 0) {
                    let joined = cleanedClauses.join(", ").trim();
                    if (joined && !/[.!?]$/.test(joined)) joined += ".";
                    keptParts.push(joined);
                }
            }
        } else {
            keptParts.push(sent);
        }
    }
    if (!deduped) return { text: String(preamble || "").trim(), deduped: false };
    const mergedParts = [];
    for (const part of keptParts) {
        const pS = String(part || "").trim();
        if (!pS) continue;
        if (mergedParts.length > 0 && /^[a-zåäö]/.test(pS)) {
            mergedParts[mergedParts.length - 1] = `${mergedParts[mergedParts.length - 1].replace(/[.\s]+$/, "")}, ${pS}`;
        } else {
            mergedParts.push(/^[a-zåäö]/.test(pS) ? (pS.charAt(0).toUpperCase() + pS.slice(1)) : pS);
        }
    }
    let locLead = mergedParts.join(" ").trim();
    if (locLead) locLead = locLead.charAt(0).toUpperCase() + locLead.slice(1);
    return { text: locLead || String(preamble || "").trim(), deduped: true };
}

export const EZ_MP_REFPACK_ROLE_KEYS = ["character", "outfit", "location", "item", "style", "voice"];
const EZ_MP_UNCLOTHED_OR_WARDROBE_RE = /\b(?:nude|naked|unclothed|undressed|bare\s+(?:skin|body|back|chest|shoulders)|topless|bottomless|avklädd|naken|utan\s+kläder|klädbyte|byter\s+kläder|tar\s+av\s+sig|strips?\s+(?:off|down)|undress(?:es|ing)?|takes?\s+off\s+(?:her|his|their)\s+(?:clothes|jacket|coat|dress|shirt|top)|changes?\s+into|new\s+outfit|different\s+outfit|showering|in\s+the\s+shower|bathtub|lingerie|bikini|swimsuit|bathrobe|towel\s+wrapped)\b/i;
const EZ_MP_UNCLOTHED_STRICT_RE = /\b(?:nude|naked|unclothed|undressed|bare\s+(?:skin|body|back|chest|shoulders)|topless|bottomless|avklädd|naken|utan\s+kläder|tar\s+av\s+sig|strips?\s+(?:off|down)|undress(?:es|ing)?|showering|in\s+the\s+shower|bathtub)\b/i;

export function ezMpNormalizeRefpackRoles(rawRoles) {
    const base = { character: true, outfit: true, location: true, item: true, style: true, voice: true };
    if (rawRoles && typeof rawRoles === "object" && !Array.isArray(rawRoles)) {
        for (const k of EZ_MP_REFPACK_ROLE_KEYS) {
            if (Object.prototype.hasOwnProperty.call(rawRoles, k)) base[k] = Boolean(rawRoles[k]);
        }
    } else if (typeof rawRoles === "string" && rawRoles.trim()) {
        const low = rawRoles.trim().toLowerCase();
        if (low !== "all" && low !== "*") {
            const toks = low.split(/[,+|/\s]+/).map(t => t.trim()).filter(Boolean);
            const alias = {
                char: "character", character: "character", face: "character", person: "character",
                outfit: "outfit", clothes: "outfit", "kläder": "outfit",
                loc: "location", location: "location", env: "location", "miljö": "location", bg: "location",
                item: "item", prop: "item", props: "item", prylar: "item",
                style: "style", stil: "style",
                voice: "voice", audio: "voice", "röst": "voice",
            };
            const resolved = new Set(toks.map(t => alias[t]).filter(Boolean));
            if (resolved.size > 0) {
                for (const k of EZ_MP_REFPACK_ROLE_KEYS) base[k] = resolved.has(k);
            }
        }
    }
    return base;
}

function ezMpDetectUnclothedOrWardrobe(text) {
    return EZ_MP_UNCLOTHED_OR_WARDROBE_RE.test(String(text || ""));
}

export function ezMpBuildDefaultSceneRoles(promptText, locationShifted = false, hasPackB = false, sceneIndex = 1) {
    const roles = { character: true, outfit: true, location: true, item: true, style: true, voice: true };
    const isStrictUnclothed = EZ_MP_UNCLOTHED_STRICT_RE.test(String(promptText || ""));
    const isWardrobeShift = ezMpDetectUnclothedOrWardrobe(promptText);
    const outfitAutoOff = isStrictUnclothed || (isWardrobeShift && !hasPackB);
    if (outfitAutoOff) roles.outfit = false;
    if (Number(sceneIndex) >= 2 && locationShifted && !hasPackB) roles.location = false;
    return { roles, outfitAutoOff };
}

function ezMpNormalizeContinuityModeLocal(rawMode, idx, mode) {
    const cLow = String(rawMode || "").trim().toLowerCase();
    if (["start", "seamless_i2v_direct", "seamless_frame_and_refpack", "hard_cut_refpack_only", "standalone"].includes(cLow)) return cLow;
    if (cLow.includes("direct_i2v") || cLow.includes("direkt_i2v") || cLow.includes("i2v_direct") || cLow.includes("0-jump") || cLow.includes("0-hopp") || cLow.includes("direct") || cLow.includes("direkt")) {
        return "seamless_i2v_direct";
    }
    if (cLow.includes("hard") || cLow.includes("refpack_only") || cLow.includes("cut") || cLow.includes("klipp")) return "hard_cut_refpack_only";
    if (cLow.includes("standalone") || cLow.includes("frist")) return "standalone";
    if (cLow.includes("krea") || cLow.includes("i2i") || cLow.includes("seamless") || cLow.includes("frame")) return "seamless_frame_and_refpack";
    if (mode === "image_batch") return "standalone";
    return idx === 1 ? "start" : "seamless_i2v_direct";
}

export function ezParseHierarchicalMovieScriptLocal(txt, mode, defaultDur, continuityStrategy = "auto_location") {
    const sceneRe = new RegExp(EZ_MP_TOP_SCENE_RE.source, "gim");
    const shotRe = new RegExp(EZ_MP_NESTED_SHOT_RE.source, "gim");
    const sceneMatches = [];
    let m;
    while ((m = sceneRe.exec(txt)) !== null) {
        sceneMatches.push({ index: m.index, end: m.index + m[0].length, raw: m[0] });
    }
    if (sceneMatches.length === 0) return null;
    const allShots = txt.match(shotRe) || [];
    if (sceneMatches.length < 2 && allShots.length < 1) return null;

    const strat = ["auto_location", "always_direct_i2v", "always_krea2_i2i"].includes(String(continuityStrategy || "").toLowerCase())
        ? String(continuityStrategy).toLowerCase()
        : "auto_location";

    const rawScenes = [];
    for (let i = 0; i < sceneMatches.length; i++) {
        const sm = sceneMatches[i];
        const endPos = i + 1 < sceneMatches.length ? sceneMatches[i + 1].index : txt.length;
        const title = sm.raw.replace(/[\[\]:\-]+/g, " ").replace(/\s+/g, " ").trim() || `Scene ${i + 1}`;
        const body = txt.slice(sm.end, endPos).trim();
        if (body) rawScenes.push({ title, body });
    }
    if (rawScenes.length === 0) return null;

    const parsedScenes = rawScenes.map((rs, idx) => {
        let work = rs.body;
        let refpack = "Follow [13]";
        let refpackB = "None";
        let explicitRolesRaw = "";
        let noOutfitTag = false;
        let noLocTag = false;
        let explicitDur = null;
        let contRaw = "";
        let bgmLoop = "Follow Global";
        let bgmDb = null;
        const mRpB = work.match(/\[\s*(?:refpack_b|pack_b|scene_pack)\s*:\s*([^\]]+)\]/i);
        if (mRpB) { refpackB = mRpB[1].trim() || "None"; work = (work.slice(0, mRpB.index) + work.slice(mRpB.index + mRpB[0].length)).trim(); }
        const mRp = work.match(/\[\s*(?:refpack|refpack_a|pack_a)\s*:\s*([^\]]+)\]/i);
        if (mRp) { refpack = mRp[1].trim(); work = (work.slice(0, mRp.index) + work.slice(mRp.index + mRp[0].length)).trim(); }
        const mRoles = work.match(/\[\s*roles?\s*:\s*([^\]]+)\]/i);
        if (mRoles) { explicitRolesRaw = mRoles[1].trim(); work = (work.slice(0, mRoles.index) + work.slice(mRoles.index + mRoles[0].length)).trim(); }
        if (/\[\s*no[_\s-]?outfit\s*\]/i.test(work)) { noOutfitTag = true; work = work.replace(/\[\s*no[_\s-]?outfit\s*\]/gi, "").trim(); }
        if (/\[\s*no[_\s-]?(?:location|loc)\s*\]/i.test(work)) { noLocTag = true; work = work.replace(/\[\s*no[_\s-]?(?:location|loc)\s*\]/gi, "").trim(); }
        const mBgmDb = work.match(/\[\s*(?:bgm_db|ambient_db|music_db)\s*:\s*(-?\d+(?:\.\d+)?)\s*(?:db)?\s*\]/i);
        if (mBgmDb) {
            const parsedDb = parseFloat(mBgmDb[1]);
            if (!Number.isNaN(parsedDb)) bgmDb = Math.max(-48, Math.min(0, parsedDb));
            work = (work.slice(0, mBgmDb.index) + work.slice(mBgmDb.index + mBgmDb[0].length)).trim();
        }
        const mBgm = work.match(/\[\s*(?:bgm|ambient|music|bgm_loop|audio_loop)\s*:\s*([^\]]+)\]/i);
        if (mBgm) {
            const rawBgm = mBgm[1].trim();
            const lowBgm = rawBgm.toLowerCase();
            if (["none", "off", "silent", "mute", "tyst"].includes(lowBgm)) bgmLoop = "None";
            else if (["follow [12]", "follow_12", "suno_12", "12"].includes(lowBgm)) bgmLoop = "Follow [12]";
            else if (["follow", "global", "follow global", "default"].includes(lowBgm)) bgmLoop = "Follow Global";
            else bgmLoop = rawBgm;
            work = (work.slice(0, mBgm.index) + work.slice(mBgm.index + mBgm[0].length)).trim();
        }
        const mDur = work.match(/\[\s*(?:dur|duration|length)\s*:\s*(\d+(?:\.\d+)?)\s*s?\s*\]/i);
        if (mDur) { explicitDur = Math.max(2, Math.min(180, parseFloat(mDur[1]) || 10)); work = (work.slice(0, mDur.index) + work.slice(mDur.index + mDur[0].length)).trim(); }
        const mCut = work.match(/\[\s*(?:cut|continuity|mode)\s*:\s*([^\]]+)\]/i);
        if (mCut) { contRaw = mCut[1].trim(); work = (work.slice(0, mCut.index) + work.slice(mCut.index + mCut[0].length)).trim(); }

        const nShotRe = new RegExp(EZ_MP_NESTED_SHOT_RE.source, "gim");
        const nMatches = [];
        let nm;
        while ((nm = nShotRe.exec(work)) !== null) {
            nMatches.push({ index: nm.index, end: nm.index + nm[0].length });
        }
        let preamble = work;
        const shots = [];
        if (nMatches.length > 0) {
            preamble = work.slice(0, nMatches[0].index).trim();
            for (let s = 0; s < nMatches.length; s++) {
                const sEnd = s + 1 < nMatches.length ? nMatches[s + 1].index : work.length;
                const sBody = work.slice(nMatches[s].end, sEnd).trim().replace(/\s*\n\s*/g, " ").replace(/\s{2,}/g, " ").trim();
                if (sBody) shots.push(sBody);
            }
        }
        const preFlat = preamble.replace(/\s+/g, " ").trim();
        return {
            index: idx + 1,
            title: rs.title,
            preamble: preFlat,
            shots,
            refpack,
            refpackB,
            explicitRolesRaw,
            noOutfitTag,
            noLocTag,
            bgmLoop,
            bgmDb,
            explicitDur,
            contRaw,
            hasDialogue: EZ_MP_DIALOGUE_CUE_RE.test(work),
            locTokens: ezMpExtractLocationTokens(preFlat + " " + shots.join(" ")),
            preambleLocs: ezMpExtractLocationTokens(preFlat),
        };
    });

    const scene1Pre = parsedScenes[0] ? parsedScenes[0].preamble : "";
    const charAnchor = parsedScenes.length >= 2 ? ezMpExtractCharacterAnchor(scene1Pre) : "";
    const refSents = ezMpSplitSentences(scene1Pre).map(ezMpNormTokenSet);
    const refClauses = [];
    for (const s of ezMpSplitSentences(scene1Pre)) {
        for (const cl of s.split(/\s*(?:—|;|,)\s*/)) {
            const ct = ezMpNormTokenSet(cl);
            if (ct.size > 0) refClauses.push(ct);
        }
    }
    const scene1PreLocs = new Set(parsedScenes[0] ? parsedScenes[0].preambleLocs : []);
    let prevLocs = new Set();

    return parsedScenes.map((ps, i) => {
        const idx = i + 1;
        let preOut = ps.preamble;
        let deduped = false;
        if (idx >= 2 && parsedScenes.length >= 2 && preOut) {
            const res = ezMpDeduplicateScenePreamble(preOut, refSents, refClauses, charAnchor, scene1PreLocs);
            preOut = res.text;
            deduped = res.deduped;
        }
        const shotCount = ps.shots.length;
        const dur = ps.explicitDur !== null
            ? ps.explicitDur
            : (shotCount >= 1 ? Math.max(5, Math.min(60, shotCount * 5)) : (Number(defaultDur) || 10));

        const curLocs = new Set(ps.locTokens);
        const curPreLocs = new Set(ps.preambleLocs);
        const newLocs = ps.locTokens.filter(t => !prevLocs.has(t));
        const hasNewPreLoc = [...curPreLocs].some(t => !prevLocs.has(t));
        let locationShifted = false;
        if (idx >= 2) {
            if (newLocs.length > 0 && (hasNewPreLoc || ezMpJaccard(curLocs, prevLocs) < 0.5)) locationShifted = true;
            else if (deduped && newLocs.length > 0) locationShifted = true;
        }

        let cont;
        if (ps.contRaw) {
            cont = ezMpNormalizeContinuityModeLocal(ps.contRaw, idx, mode);
        } else if (mode === "image_batch") {
            cont = "standalone";
        } else if (idx === 1) {
            cont = "start";
        } else if (strat === "always_direct_i2v") {
            cont = "seamless_i2v_direct";
        } else if (strat === "always_krea2_i2i") {
            cont = "seamless_frame_and_refpack";
        } else if (locationShifted) {
            cont = "hard_cut_refpack_only";
        } else {
            cont = "seamless_i2v_direct";
        }

        const sections = [];
        if (preOut) sections.push(preOut);
        ps.shots.forEach((sTxt, sIdx) => sections.push(`[Shot ${sIdx + 1}]\n${sTxt}`));
        const finalPrompt = ezMpAutoWrapQuotedDialogueTags(sections.join("\n\n").trim());
        if (curLocs.size > 0) prevLocs = curLocs;

        const hasPackB = Boolean(ps.refpackB && !["none", "follow [13]"].includes(ps.refpackB.toLowerCase()));
        let rpRoles;
        let outfitAutoOff = false;
        if (ps.explicitRolesRaw) {
            rpRoles = ezMpNormalizeRefpackRoles(ps.explicitRolesRaw);
        } else {
            const defR = ezMpBuildDefaultSceneRoles(finalPrompt, locationShifted, hasPackB, idx);
            rpRoles = defR.roles;
            outfitAutoOff = defR.outfitAutoOff;
        }
        if (ps.noOutfitTag) { rpRoles.outfit = false; outfitAutoOff = true; }
        if (ps.noLocTag) rpRoles.location = false;

        return {
            id: `scene_${String(idx).padStart(2, "0")}`,
            index: idx,
            scene_title: ps.title,
            enabled: true,
            prompt: finalPrompt,
            negative_override: "",
            refpack_file: ps.refpack,
            refpack_b_file: ps.refpackB,
            refpack_roles: rpRoles,
            outfit_auto_disabled: outfitAutoOff,
            refpack_role_filter: "ALL",
            continuity_mode: cont,
            duration_sec: dur,
            shot_count: shotCount,
            location_summary: (newLocs.length > 0 ? newLocs : ps.locTokens).slice(0, 4).join(", "),
            boilerplate_deduped: deduped,
            has_dialogue: ps.hasDialogue,
            bgm_loop_file: ps.bgmLoop || "Follow Global",
            bgm_volume_db: ps.bgmDb,
            seed_offset: 0,
            status: "pending",
            video_path: "",
            last_frame_path: "",
            staged_input_name: "",
        };
    }).filter(c => c.prompt);
}

export function ezSplitTextToSceneCardsLocal(rawText, mode = "video_movie", defaultDur = 10.0, continuityStrategy = "auto_location") {
    const txt = String(rawText || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
    if (!txt) return [];
    const hasHr = /^\s*(?:---+|===+|\*\*\*+)\s*$/m.test(txt);
    if (!hasHr) {
        const hier = ezParseHierarchicalMovieScriptLocal(txt, mode, defaultDur, continuityStrategy);
        if (hier && hier.length > 0) return hier;
    }
    const strat = ["auto_location", "always_direct_i2v", "always_krea2_i2i"].includes(String(continuityStrategy || "").toLowerCase())
        ? String(continuityStrategy).toLowerCase()
        : "auto_location";
    let blocks = [];
    if (hasHr) {
        blocks = txt.split(/^\s*(?:---+|===+|\*\*\*+)\s*$/m).map(s => s.trim()).filter(Boolean);
    } else if (/^\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?/im.test(txt)) {
        blocks = txt
            .split(/^(?=\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?)/im)
            .map(s => s.replace(/^\s*\[?\s*(?:scene|scen|prompt|shot|akt|act)\s*\d+\s*[\]:\-]?\s*/i, "").trim())
            .filter(Boolean);
    } else if ((txt.match(/^\s*\d+[\.\)]\s+\S+/gm) || []).length >= 2) {
        blocks = txt
            .split(/^(?=\s*\d+[\.\)]\s+)/m)
            .map(s => s.replace(/^\s*\d+[\.\)]\s+/, "").trim())
            .filter(Boolean);
    } else if (txt.includes("\n\n")) {
        const cands = txt.split(/\n\s*\n+/).map(s => s.trim()).filter(Boolean);
        blocks = cands.length >= 2 ? cands : [txt];
    } else {
        blocks = [txt];
    }
    return blocks.map((blk, i) => {
        let p = blk;
        let refpack = "Follow [13]";
        let refpackB = "None";
        let explicitRolesRaw = "";
        let noOutfitTag = false;
        let noLocTag = false;
        let dur = Number(defaultDur) || 10;
        let explicitDur = false;
        let contRaw = "";
        let bgmLoop = "Follow Global";
        let bgmDb = null;
        const mRpB = p.match(/\[\s*(?:refpack_b|pack_b|scene_pack)\s*:\s*([^\]]+)\]/i);
        if (mRpB) { refpackB = mRpB[1].trim() || "None"; p = (p.slice(0, mRpB.index) + p.slice(mRpB.index + mRpB[0].length)).trim(); }
        const mRp = p.match(/\[\s*(?:refpack|refpack_a|pack_a)\s*:\s*([^\]]+)\]/i);
        if (mRp) { refpack = mRp[1].trim(); p = (p.slice(0, mRp.index) + p.slice(mRp.index + mRp[0].length)).trim(); }
        const mRoles = p.match(/\[\s*roles?\s*:\s*([^\]]+)\]/i);
        if (mRoles) { explicitRolesRaw = mRoles[1].trim(); p = (p.slice(0, mRoles.index) + p.slice(mRoles.index + mRoles[0].length)).trim(); }
        if (/\[\s*no[_\s-]?outfit\s*\]/i.test(p)) { noOutfitTag = true; p = p.replace(/\[\s*no[_\s-]?outfit\s*\]/gi, "").trim(); }
        if (/\[\s*no[_\s-]?(?:location|loc)\s*\]/i.test(p)) { noLocTag = true; p = p.replace(/\[\s*no[_\s-]?(?:location|loc)\s*\]/gi, "").trim(); }
        const mBgmDb = p.match(/\[\s*(?:bgm_db|ambient_db|music_db)\s*:\s*(-?\d+(?:\.\d+)?)\s*(?:db)?\s*\]/i);
        if (mBgmDb) {
            const parsedDb = parseFloat(mBgmDb[1]);
            if (!Number.isNaN(parsedDb)) bgmDb = Math.max(-48, Math.min(0, parsedDb));
            p = (p.slice(0, mBgmDb.index) + p.slice(mBgmDb.index + mBgmDb[0].length)).trim();
        }
        const mBgm = p.match(/\[\s*(?:bgm|ambient|music|bgm_loop|audio_loop)\s*:\s*([^\]]+)\]/i);
        if (mBgm) {
            const rawBgm = mBgm[1].trim();
            const lowBgm = rawBgm.toLowerCase();
            if (["none", "off", "silent", "mute", "tyst"].includes(lowBgm)) bgmLoop = "None";
            else if (["follow [12]", "follow_12", "suno_12", "12"].includes(lowBgm)) bgmLoop = "Follow [12]";
            else if (["follow", "global", "follow global", "default"].includes(lowBgm)) bgmLoop = "Follow Global";
            else bgmLoop = rawBgm;
            p = (p.slice(0, mBgm.index) + p.slice(mBgm.index + mBgm[0].length)).trim();
        }
        const mDur = p.match(/\[\s*(?:dur|duration|length)\s*:\s*(\d+(?:\.\d+)?)\s*s?\s*\]/i);
        if (mDur) { dur = Math.max(2, Math.min(180, parseFloat(mDur[1]) || dur)); explicitDur = true; p = (p.slice(0, mDur.index) + p.slice(mDur.index + mDur[0].length)).trim(); }
        const mCut = p.match(/\[\s*(?:cut|continuity|mode)\s*:\s*([^\]]+)\]/i);
        if (mCut) { contRaw = mCut[1].trim(); p = (p.slice(0, mCut.index) + p.slice(mCut.index + mCut[0].length)).trim(); }
        const nestedShots = p.match(new RegExp(EZ_MP_NESTED_SHOT_RE.source, "gim")) || [];
        const shotCount = nestedShots.length;
        if (!explicitDur && shotCount >= 2) dur = Math.max(5, Math.min(60, shotCount * 5));
        const cleanP = ezMpAutoWrapQuotedDialogueTags(p.replace(/[ \t]{2,}/g, " ").trim());

        let cont;
        if (contRaw) cont = ezMpNormalizeContinuityModeLocal(contRaw, i + 1, mode);
        else if (mode === "image_batch") cont = "standalone";
        else if (i === 0) cont = "start";
        else if (strat === "always_krea2_i2i") cont = "seamless_frame_and_refpack";
        else cont = "seamless_i2v_direct";

        const hasPackB = Boolean(refpackB && !["none", "follow [13]"].includes(refpackB.toLowerCase()));
        let rpRoles;
        let outfitAutoOff = false;
        if (explicitRolesRaw) {
            rpRoles = ezMpNormalizeRefpackRoles(explicitRolesRaw);
        } else {
            const defR = ezMpBuildDefaultSceneRoles(cleanP, false, hasPackB, i + 1);
            rpRoles = defR.roles;
            outfitAutoOff = defR.outfitAutoOff;
        }
        if (noOutfitTag) { rpRoles.outfit = false; outfitAutoOff = true; }
        if (noLocTag) rpRoles.location = false;

        return {
            id: `scene_${String(i + 1).padStart(2, "0")}`,
            index: i + 1,
            scene_title: `Scene ${i + 1}`,
            enabled: true,
            prompt: cleanP,
            negative_override: "",
            refpack_file: refpack,
            refpack_b_file: refpackB,
            refpack_roles: rpRoles,
            outfit_auto_disabled: outfitAutoOff,
            refpack_role_filter: "ALL",
            continuity_mode: cont,
            duration_sec: dur,
            shot_count: shotCount,
            location_summary: ezMpExtractLocationTokens(cleanP).slice(0, 4).join(", "),
            boilerplate_deduped: false,
            has_dialogue: EZ_MP_DIALOGUE_CUE_RE.test(cleanP),
            bgm_loop_file: bgmLoop,
            bgm_volume_db: bgmDb,
            seed_offset: 0,
            status: "pending",
            video_path: "",
            last_frame_path: "",
            staged_input_name: "",
        };
    }).filter(c => c.prompt);
}

export async function ezFetchSequencerRefpacks() {
    try {
        const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/refpacks");
        if (resp && resp.ok) {
            const data = await resp.json();
            if (data && Array.isArray(data.refpacks) && data.refpacks.length > 0) {
                EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks = data.refpacks;
                EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded = true;
                return data.refpacks;
            }
        }
    } catch (e) {}
    return EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks;
}

export async function ezFetchSequencerAudioLoops() {
    try {
        const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/audio_files");
        if (resp && resp.ok) {
            const data = await resp.json();
            if (data && Array.isArray(data.audio_files) && data.audio_files.length > 0) {
                EZ_MULTI_PROMPT_RUNNER_STATE.cachedAudioLoops = data.audio_files;
                EZ_MULTI_PROMPT_RUNNER_STATE.audioLoopsLoaded = true;
                return data.audio_files;
            }
        }
    } catch (e) {}
    return EZ_MULTI_PROMPT_RUNNER_STATE.cachedAudioLoops;
}

export function ezFindSiblingNodeByBaseType(anchorNode, baseTypeName) {
    if (!app || !app.graph || !Array.isArray(app.graph._nodes)) return null;
    const myEd = detectEzNodeEdition(anchorNode);
    const sameEd = app.graph._nodes.find(n => n && stripEzEditionSuffix(n.type) === baseTypeName && detectEzNodeEdition(n) === myEd);
    return sameEd || app.graph._nodes.find(n => n && stripEzEditionSuffix(n.type) === baseTypeName) || null;
}

export function ezSetNodeWidgetValue(targetNode, widgetName, val) {
    if (!targetNode || !Array.isArray(targetNode.widgets)) return false;
    const w = targetNode.widgets.find(x => x && x.name === widgetName);
    if (!w) return false;
    w.value = val;
    targetNode.properties = targetNode.properties || {};
    targetNode.properties._ez_widget_map = targetNode.properties._ez_widget_map || {};
    targetNode.properties._ez_widget_map[widgetName] = val;
    if (typeof w.callback === "function") {
        try { w.callback(val, app.canvas, targetNode, [0, 0], null); } catch (e) {}
    }
    return true;
}

export function ezWaitForSingleComfyQueueCompletion(vaultNodeId) {
    return new Promise((resolve, reject) => {
        let settled = false;
        let capturedVaultOutput = null;
        let capturedImagesOutput = null;
        let capturedSunoOutput = null;
        const cleanup = () => {
            try { api.removeEventListener("executed", onExecuted); } catch (e) {}
            try { api.removeEventListener("executing", onExecuting); } catch (e) {}
            try { api.removeEventListener("execution_error", onError); } catch (e) {}
            try { api.removeEventListener("execution_interrupted", onInterrupted); } catch (e) {}
        };
        const finishOk = () => {
            if (settled) return;
            settled = true;
            cleanup();
            resolve({ vault: capturedVaultOutput, images: capturedImagesOutput, suno: capturedSunoOutput });
        };
        const finishErr = (msg) => {
            if (settled) return;
            settled = true;
            cleanup();
            reject(new Error(msg));
        };
        const onExecuted = (ev) => {
            const d = (ev && ev.detail) || {};
            const out = d.output || {};
            if (Array.isArray(out.ez_video) && out.ez_video.length > 0) {
                capturedVaultOutput = out.ez_video[0];
            } else if (vaultNodeId && String(d.node) === String(vaultNodeId) && Array.isArray(out.gifs) && out.gifs.length > 0) {
                capturedVaultOutput = out.gifs[0];
            }
            if (Array.isArray(out.ez_images) && out.ez_images.length > 0) {
                capturedImagesOutput = out.ez_images;
            } else if (!capturedImagesOutput && Array.isArray(out.images) && out.images.length > 0) {
                capturedImagesOutput = out.images;
            }
            if (Array.isArray(out.ez_suno_studio) && out.ez_suno_studio.length > 0) {
                capturedSunoOutput = out.ez_suno_studio[0];
            }
        };
        const onExecuting = (ev) => {
            const d = ev ? ev.detail : null;
            if (d === null || (typeof d === "object" && d && d.node === null)) {
                setTimeout(finishOk, 120);
            }
        };
        const onError = (ev) => {
            const d = (ev && ev.detail) || {};
            finishErr(d.exception_message || "ComfyUI execution error");
        };
        const onInterrupted = () => finishErr("Execution interrupted by user");
        api.addEventListener("executed", onExecuted);
        api.addEventListener("executing", onExecuting);
        api.addEventListener("execution_error", onError);
        api.addEventListener("execution_interrupted", onInterrupted);
    });
}

function ezMpReadActiveNode06Horizon(node) {
    const node06 = ezFindSiblingNodeByBaseType(node, "EZCinematrixVideoDirector");
    if (node06 && Array.isArray(node06.widgets)) {
        const w = node06.widgets.find(x => x && x.name === "temporal_window_horizon");
        if (w && w.value !== undefined && w.value !== null) {
            return String(w.value).trim();
        }
    }
    return "auto";
}

function ezMpResolveShotWindowStepSec(horizonStr) {
    const low = String(horizonStr || "auto").trim().toLowerCase();
    return /^(?:10s|10_sec|10-sec)/.test(low) ? 10.0 : 5.0;
}

function ezMpComputeShotBudget(durationSec, horizonStr) {
    const step = ezMpResolveShotWindowStepSec(horizonStr);
    const dur = Math.max(2, Math.min(180, Number(durationSec) || 10));
    return Math.max(1, Math.min(36, Math.ceil((dur / step) - 1e-6)));
}

function ezMpSplitPromptPreambleAndShots(promptText) {
    const work = String(promptText || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").trim();
    if (!work) return { preamble: "", shots: [] };
    const reShot = new RegExp(EZ_MP_NESTED_SHOT_RE.source, "gim");
    const matches = [];
    let m;
    while ((m = reShot.exec(work)) !== null) {
        matches.push({ index: m.index, end: m.index + m[0].length });
    }
    if (matches.length === 0) return { preamble: work, shots: [] };
    const preamble = work.slice(0, matches[0].index).trim();
    const shots = [];
    for (let i = 0; i < matches.length; i++) {
        const endPos = i + 1 < matches.length ? matches[i + 1].index : work.length;
        const body = work.slice(matches[i].end, endPos).trim().replace(/\s*\n\s*/g, " ").replace(/\s{2,}/g, " ").trim();
        if (body) shots.push(body);
    }
    return { preamble, shots };
}

function ezMpComposePromptFromParts(preamble, shots) {
    const sections = [];
    const pre = String(preamble || "").trim();
    if (pre) sections.push(pre);
    (shots || []).forEach((sTxt, idx) => {
        const clean = String(sTxt || "").replace(/\s+/g, " ").trim();
        if (clean) sections.push(`[Shot ${idx + 1}]\n${clean}`);
    });
    return sections.join("\n\n").trim();
}

function ezMpSyncSceneShotsToDuration(sc, horizonStr) {
    const targetBudget = ezMpComputeShotBudget(sc && sc.duration_sec, horizonStr);
    const { preamble, shots: activeShots } = ezMpSplitPromptPreambleAndShots(sc && sc.prompt);
    const paused = Array.isArray(sc && sc.paused_shots)
        ? sc.paused_shots.map(x => String(x || "").replace(/\s+/g, " ").trim()).filter(Boolean)
        : [];
    if (activeShots.length === 0) {
        if (sc) {
            sc.paused_shots = paused;
            sc.shot_count = 0;
            sc.target_shot_budget = targetBudget;
        }
        return { action: "none", delta: 0, activeCount: 0, pausedCount: paused.length, targetBudget };
    }
    let action = "none";
    let delta = 0;
    let nextActive = activeShots.slice();
    let nextPaused = paused.slice();
    if (nextActive.length > targetBudget) {
        const excess = nextActive.slice(targetBudget);
        nextActive = nextActive.slice(0, targetBudget);
        nextPaused = excess.concat(nextPaused);
        action = "paused";
        delta = excess.length;
    } else if (nextActive.length < targetBudget && nextPaused.length > 0) {
        const need = targetBudget - nextActive.length;
        const restored = nextPaused.slice(0, need);
        nextPaused = nextPaused.slice(restored.length);
        nextActive = nextActive.concat(restored);
        action = "restored";
        delta = restored.length;
    }
    if (sc) {
        if (action !== "none") {
            sc.prompt = ezMpComposePromptFromParts(preamble, nextActive);
        }
        sc.paused_shots = nextPaused;
        sc.shot_count = nextActive.length;
        sc.target_shot_budget = targetBudget;
    }
    return { action, delta, activeCount: nextActive.length, pausedCount: nextPaused.length, targetBudget };
}

function ezIsAutoSequencerStagedImage(rawName) {
    const norm = String(rawName || "").trim().replace(/\\/g, "/").toLowerCase();
    if (!norm || norm === "none") return false;
    const base = norm.split("/").pop() || "";
    if (norm.startsWith("ez_sequencer/") || norm.includes("/ez_sequencer/")) return true;
    return base.endsWith("_char_frame.png") || base.endsWith("_last_frame.png");
}

function ezHasCleanSlot1ImageForNode(anchorNode) {
    const n13 = ezFindSiblingNodeByBaseType(anchorNode, "EZCinematrixOmniReferenceLoader");
    const s1 = n13 && Array.isArray(n13.widgets) ? String((n13.widgets.find(w => w && w.name === "slot1_master_image") || {}).value || "").trim() : "";
    return Boolean(s1 && s1.toLowerCase() !== "none" && !ezIsAutoSequencerStagedImage(s1));
}

function ezResolveSlot1HeroCharacterImageForNode(anchorNode) {
    const n13 = ezFindSiblingNodeByBaseType(anchorNode, "EZCinematrixOmniReferenceLoader");
    const n01 = ezFindSiblingNodeByBaseType(anchorNode, "EZCinematrixCanvasIngest");
    const s1 = n13 && Array.isArray(n13.widgets) ? String((n13.widgets.find(w => w && w.name === "slot1_master_image") || {}).value || "").trim() : "";
    if (s1 && s1.toLowerCase() !== "none" && !ezIsAutoSequencerStagedImage(s1)) return s1;
    const s2 = n13 && Array.isArray(n13.widgets) ? String((n13.widgets.find(w => w && w.name === "slot2_person_image") || {}).value || "").trim() : "";
    if (s2 && s2.toLowerCase() !== "none" && !ezIsAutoSequencerStagedImage(s2)) return s2;
    const src01 = n01 && Array.isArray(n01.widgets) ? String((n01.widgets.find(w => w && w.name === "source_image") || {}).value || "").trim() : "";
    if (src01 && src01.toLowerCase() !== "none" && !ezIsAutoSequencerStagedImage(src01)) return src01;
    return "";
}

function ezClassifyImageModelLabel(rawUnetName, rawClipOrArch = "") {
    const cleanFile = String(rawUnetName || "")
        .replace(/^\s*\[(?:LOCAL|CLOUD)\]\s*/i, "")
        .trim();
    const uLow = cleanFile.toLowerCase();
    const cLow = String(rawClipOrArch || "").trim().toLowerCase();
    const hasFile = Boolean(uLow && uLow !== "none" && !uLow.startsWith("("));

    const matchArch = (txt) => {
        if (!txt) return "";
        if (txt.includes("moss")) return "MOSS-Image";
        if (txt.includes("anima")) return "Anima";
        if (txt.includes("illustrious") || txt.includes("ilxl") || txt.includes("noob") || txt.includes("wai") || txt.includes("hassaku") || txt.includes("oneobsession")) return "Illustrious";
        if (txt.includes("pony") || txt.includes("pdxl")) return "Pony";
        if (txt.includes("sdxl") || txt.includes("juggernaut") || txt.includes("realvis") || txt.includes("cyberrealistic") || txt.includes("biglust") || txt.includes("epicrealism")) return "SDXL";
        if (txt.includes("minimax") || txt.includes("h3_image")) return "MiniMax-Image";
        if (txt.includes("qwen_image") || txt.includes("qwen-image") || txt.includes("qwenimage")) return "Qwen-Image";
        if (txt.includes("krea") || txt.includes("flux_2") || txt.includes("flux2")) return "Krea-2";
        if (txt.includes("flux") || txt.includes("schnell") || txt.includes("dev_fp8") || txt.includes("chroma") || txt.includes("kontext")) return "Flux";
        if (txt.includes("sd3")) return "SD3";
        return "";
    };

    let label = hasFile ? matchArch(uLow) : "";
    if (!label && cLow && !cLow.includes("auto")) {
        label = matchArch(cLow);
    }
    if (!label) label = "Image [03–04]";
    const shortFile = hasFile ? cleanFile.split(/[\\/]/).pop() : "";
    return { label, filename: shortFile, raw: cleanFile };
}

function ezResolveActiveImageModelInfoForNode(anchorNode) {
    const n03 = ezFindSiblingNodeByBaseType(anchorNode, "EZCinematrixImageModelAndLoraSplitter");
    const n10 = ezFindSiblingNodeByBaseType(anchorNode, "EZCinematrixCivitaiController");
    const getW = (n, wName) => (n && Array.isArray(n.widgets))
        ? String((n.widgets.find(w => w && w.name === wName) || {}).value || "").trim()
        : "";
    const u03 = getW(n03, "unet_name");
    const c03 = getW(n03, "clip_type");
    const u10 = getW(n10, "image_unet_name");
    const a10 = getW(n10, "image_architecture");
    const validU03 = Boolean(u03 && u03.toLowerCase() !== "none" && !u03.startsWith("("));
    const validU10 = Boolean(u10 && u10.toLowerCase() !== "none" && !u10.startsWith("("));
    const chosenFile = validU03 ? u03 : (validU10 ? u10 : "");
    const chosenHint = validU03 ? c03 : (validU10 ? a10 : c03);
    return ezClassifyImageModelLabel(chosenFile, chosenHint);
}

function ezMpCollectActive02And06Settings(node) {
    const node02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
        ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
    const get02 = (wName, fallback = "") => {
        if (!node02 || !Array.isArray(node02.widgets)) return fallback;
        const w = node02.widgets.find(x => x && x.name === wName);
        return (w && w.value !== undefined && w.value !== null) ? w.value : fallback;
    };
    return {
        temporal_window_horizon: ezMpReadActiveNode06Horizon(node),
        vlm_model_name: String(get02("vlm_model_name", "") || ""),
        lm_studio_endpoint: String(get02("lm_studio_endpoint", "") || ""),
        style_target: String(get02("style_target", "cinematic 35mm") || "cinematic 35mm"),
        lighting_ambient: String(get02("lighting_ambient", "auto") || "auto"),
        camera_movement: String(get02("camera_movement", "auto") || "auto"),
        camera_zoom: String(get02("camera_zoom", "medium-shot") || "medium-shot"),
        subject_1_age: String(get02("subject_1_age", "") || ""),
        audio_soundtrack_mode: String(get02("audio_soundtrack_mode", "sfx_and_speech") || "sfx_and_speech"),
        content_rating_mode: String(get02("content_rating_mode", "") || ""),
        compiler_seed: Number(get02("compiler_seed", 42) || 42),
        has_hero_slot1: Boolean(ezResolveSlot1HeroCharacterImageForNode(node)),
    };
}

export function mountEzMultiPromptSequencerWidget(node, defaultMode = "image_batch") {
    if (!node) return;
    hideRawCustomNegativeWidget(node, "multi_prompt_queue_json");
    const getBackingWidget = () => (Array.isArray(node.widgets) ? node.widgets.find(w => w && w.name === "multi_prompt_queue_json") : null);

    const makeDefaultState = () => ({
        schema: "ez_multi_prompt_queue_v1",
        project_id: `movie_${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, "").slice(0, 14)}`,
        mode: defaultMode === "video_movie" ? "video_movie" : "image_batch",
        global_seed_step: "increment",
        stitch_transition: "micro_audio_xfade",
        vlm_compile_mode: "auto",
        continuity_strategy: "auto_location",
        auto_shot_sync: true,
        vibe_last_prompt: "",
        vibe_scene_count: 4,
        vibe_scene_duration_mode: "20",
        vibe_dialogue_mode: "follow_02",
        hero_character_refpack: "Follow [13]",
        lock_slot1_character_chain: true,
        bgm_routing_mode: "master_stitch",
        hourglass_pipeline_mode: "auto_smart",
        global_bgm_loop: "Follow [12]",
        bgm_volume_db: -14.0,
        bgm_scene_crossfade_sec: 1.2,
        bgm_audio_path: "",
        master_video_info: null,
        scenes: [],
    });

    const loadStateFromWidget = () => {
        const w = getBackingWidget();
        const raw = w ? String(w.value || "").trim() : "";
        if (raw && raw.startsWith("{")) {
            try {
                const parsed = JSON.parse(raw);
                if (parsed && typeof parsed === "object") {
                    const st = Object.assign(makeDefaultState(), parsed);
                    if (String(parsed.bgm_routing_mode || "").toLowerCase() === "live_ez12_per_scene" && parsed.bgm_routing_mode_explicit !== true) {
                        st.bgm_routing_mode = "master_stitch";
                    }
                    if (!st.hourglass_pipeline_mode) {
                        st.hourglass_pipeline_mode = "auto_smart";
                    }
                    st.scenes = Array.isArray(parsed.scenes) ? parsed.scenes : [];
                    return st;
                }
            } catch (e) {}
        }
        return makeDefaultState();
    };

    const persistState = (st) => {
        node._ezMpState = st;
        const w = getBackingWidget();
        const payload = (st.scenes && st.scenes.length > 0)
            ? JSON.stringify(st, (k, v) => (k === "_charBankNotice" ? undefined : v))
            : "";
        if (w) {
            w.value = payload;
            node.properties = node.properties || {};
            node.properties._ez_widget_map = node.properties._ez_widget_map || {};
            node.properties._ez_widget_map.multi_prompt_queue_json = payload;
        }
    };

    if (!node._ezMpState) {
        node._ezMpState = loadStateFromWidget();
    }

    if (!node._ezMpDom) {
        const wrap = document.createElement("div");
        wrap.style.cssText = "background:#090b12;border:1px solid rgba(56,189,248,0.45);border-radius:6px;padding:7px;margin-top:4px;font-family:monospace;color:#e2e8f0;display:flex;flex-direction:column;gap:7px;box-sizing:border-box;width:100%;overflow-x:hidden;";
        wrap.innerHTML = `
          <div style="display:flex;align-items:center;gap:6px;">
            <button type="button" class="ez-mp-toggle-btn" style="flex:1;background:linear-gradient(90deg,#0f172a,#172554);color:#bae6fd;border:1px solid #38bdf8;border-radius:4px;padding:6px 9px;font-size:10.5px;font-weight:bold;cursor:pointer;display:flex;justify-content:space-between;align-items:center;gap:6px;">
              <span class="ez-mp-title">📋 MULTI-PROMPT & SCENE SEQUENCER</span>
              <span class="ez-mp-badge" style="background:#0c4a6e;color:#7dd3fc;border:1px solid #38bdf8;border-radius:3px;padding:1px 6px;font-size:9.5px;">0 SCENES</span>
            </button>
            <button type="button" class="ez-mp-popout-btn" title="${_mpBi("Open spacious Pop-Out Studio Modal for easy scene, script & audio editing", "Öppna rymlig Pop-Out Studio Modal för enkel redigering av scener, text & ljud")}" style="background:linear-gradient(90deg,#0e7490,#0284c7);color:#f0f9ff;border:1px solid #38bdf8;border-radius:4px;padding:6px 9px;font-size:10px;font-weight:bold;cursor:pointer;white-space:nowrap;">🗖 Studio</button>
          </div>
          <div class="ez-mp-body" style="display:none;flex-direction:column;gap:7px;border-top:1px solid #1e293b;padding-top:7px;">
            <div style="display:flex;gap:4px;flex-wrap:wrap;align-items:center;">
              <select class="ez-mp-mode-sel" style="background:#0f172a;color:#38bdf8;border:1px solid #334155;border-radius:4px;padding:3px 5px;font-size:9.5px;font-weight:bold;">
                <option value="image_batch">🖼️ Image Batch</option>
                <option value="video_movie">🎬 Long-Film Video</option>
              </select>
              <button type="button" class="ez-mp-add-btn" style="background:#065f46;color:#d1fae5;border:1px solid #10b981;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">+ Add Scene</button>
              <button type="button" class="ez-mp-vibe-btn" title="${_mpBi("Turn a short idea (e.g. sad girl in a futuristic city) into complete scene cards with Allan Ballan", "Vibe-koda en kort idé (t.ex. sad girl in a futuristic city) till klara scenkort med Allan Ballan")}" style="background:linear-gradient(90deg,#7e22ce,#c026d3);color:#ffffff;border:1px solid #f0abfc;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">✨ Vibe Script</button>
              <button type="button" class="ez-mp-paste-btn" style="background:#1e1b4b;color:#c7d2fe;border:1px solid #6366f1;border-radius:4px;padding:3px 7px;font-size:9.5px;font-weight:bold;cursor:pointer;">📋 Paste Script</button>
              <button type="button" class="ez-mp-from02-btn" title="Import & split script directly from Node [02] user_input" style="background:#172554;color:#93c5fd;border:1px solid #3b82f6;border-radius:4px;padding:3px 6px;font-size:9px;font-weight:bold;cursor:pointer;">📥 From [02]</button>
              <button type="button" class="ez-mp-import-btn" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:4px;padding:3px 6px;font-size:9px;cursor:pointer;">📂 Import</button>
              <button type="button" class="ez-mp-export-btn" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:4px;padding:3px 6px;font-size:9px;cursor:pointer;">💾 Export</button>
              <button type="button" class="ez-mp-clear-btn" style="margin-left:auto;background:#450a0a;color:#fecaca;border:1px solid #b91c1c;border-radius:4px;padding:3px 6px;font-size:9px;cursor:pointer;">✕</button>
            </div>
            <div class="ez-mp-vibe-drawer" style="display:none;flex-direction:column;gap:5px;background:#160c24;border:1px solid #a855f7;border-radius:5px;padding:6px;">
              <div style="font-size:9px;color:#e9d5ff;"><b>✨ ALLAN BALLAN VIBE-TO-MOVIE BUILDER</b> — ${_mpBi("Write a short idea (any language) to build ready scene cards matching your active <b>[02]</b> &amp; <b>[06]</b> settings. Full scripts via Paste/From [02]/Import still work as usual.", "Skriv en kort idé (svenska eller engelska) så byggs klara scenkort efter dina aktiva inställningar i <b>[02]</b> &amp; <b>[06]</b>. Egna långa manus via Paste/From [02]/Import fungerar precis som vanligt.")}</div>
              <textarea class="ez-mp-vibe-ta" rows="2" placeholder="${_mpBi("e.g. sad girl in a futuristic city walking home in neon rain...", "t.ex. sad girl in a futuristic city walking home in neon rain...")}" style="width:100%;box-sizing:border-box;background:#080512;color:#f3e8ff;border:1px solid #7e22ce;border-radius:4px;padding:5px;font-family:monospace;font-size:10.5px;resize:vertical;"></textarea>
              <div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:4px;">
                <label style="display:flex;flex-direction:column;gap:2px;font-size:8px;color:#d8b4fe;">${_mpBi("Scenes (1–12)", "Scener (1–12)")}
                  <input type="number" class="ez-mp-vibe-count" min="1" max="12" step="1" value="4" style="background:#080512;color:#f5d0fe;border:1px solid #6b21a8;border-radius:3px;padding:2px 4px;font-size:9px;text-align:center;" />
                </label>
                <label style="display:flex;flex-direction:column;gap:2px;font-size:8px;color:#d8b4fe;">${_mpBi("Duration / Scene", "Tid / Scen")}
                  <select class="ez-mp-vibe-dur" style="background:#080512;color:#f5d0fe;border:1px solid #6b21a8;border-radius:3px;padding:2px 3px;font-size:8.5px;">
                    <option value="20" selected>20s (4 shots)</option>
                    <option value="15">15s (3 shots)</option>
                    <option value="10">10s (2 shots)</option>
                    <option value="auto_mixed">${_mpBi("Auto / Mixed", "Auto / Mixad")}</option>
                  </select>
                </label>
                <label style="display:flex;flex-direction:column;gap:2px;font-size:8px;color:#d8b4fe;">${_mpBi("Dialogue", "Dialog")}
                  <select class="ez-mp-vibe-dlg" style="background:#080512;color:#f5d0fe;border:1px solid #6b21a8;border-radius:3px;padding:2px 3px;font-size:8.5px;">
                    <option value="follow_02" selected>${_mpBi("Follow [02]", "Följ [02]")}</option>
                    <option value="with_dialogue">${_mpBi("With dialogue", "Med dialog")}</option>
                    <option value="silent_sfx">${_mpBi("Silent / SFX only", "Stum / Bara SFX")}</option>
                  </select>
                </label>
                <label style="display:flex;flex-direction:column;gap:2px;font-size:8px;color:#d8b4fe;">${_mpBi("Insert", "Infoga")}
                  <select class="ez-mp-vibe-insert" style="background:#080512;color:#f5d0fe;border:1px solid #6b21a8;border-radius:3px;padding:2px 3px;font-size:8.5px;">
                    <option value="replace" selected>${_mpBi("Replace queue", "Ersätt kö")}</option>
                    <option value="append">${_mpBi("Append to end", "Lägg till sist")}</option>
                  </select>
                </label>
              </div>
              <div style="display:flex;gap:4px;">
                <button type="button" class="ez-mp-vibe-apply" style="flex:1;background:linear-gradient(90deg,#7e22ce,#c026d3);color:#fff;border:1px solid #f0abfc;border-radius:4px;padding:4px 8px;font-size:9.5px;font-weight:bold;cursor:pointer;">${_mpBi("✨ Build Scene Cards (Allan Ballan)", "✨ Bygg Scenkort (Allan Ballan)")}</button>
                <button type="button" class="ez-mp-vibe-cancel" style="background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:4px;padding:4px 8px;font-size:9.5px;cursor:pointer;">${_mpBi("Close", "Stäng")}</button>
              </div>
            </div>
            <div class="ez-mp-paste-drawer" style="display:none;flex-direction:column;gap:4px;background:#0d1321;border:1px solid #4f46e5;border-radius:5px;padding:6px;">
              <div style="font-size:9px;color:#a5b4fc;">Supports nested Movie Scripts (<b>Scene 1:</b> + <b>[Shot 1]..[Shot 4]</b> ➔ auto 20s, dedup &amp; Direct I2V / Hard Cut), <b>---</b>, or numbered lists. Tags: <code>[refpack: char]</code> <code>[refpack_b: env]</code> <code>[no_outfit]</code> <code>[bgm: rain.mp3]</code> <code>[bgm_db: -22]</code> <code>[duration: 20s]</code> <code>[cut: direct_i2v|krea2_i2i|hard|standalone]</code></div>
              <textarea class="ez-mp-paste-ta" rows="5" placeholder="Scene 1:\nOpening setting...\n[Shot 1]\nAction & dialogue...\n\nScene 2:\nNew location...\n[Shot 5]\nNext beat..." style="width:100%;box-sizing:border-box;background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:4px;padding:6px;font-family:monospace;font-size:11px;line-height:1.45;resize:vertical;"></textarea>
              <div style="display:flex;gap:4px;">
                <button type="button" class="ez-mp-paste-apply" style="flex:1;background:#4f46e5;color:#fff;border:none;border-radius:4px;padding:4px 8px;font-size:9.5px;font-weight:bold;cursor:pointer;">⚡ Split into Scene Cards</button>
                <button type="button" class="ez-mp-paste-cancel" style="background:#1e293b;color:#94a3b8;border:1px solid #334155;border-radius:4px;padding:4px 8px;font-size:9.5px;cursor:pointer;">Close</button>
              </div>
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;background:#0f172a;padding:5px;border-radius:4px;border:1px solid #1e293b;">
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">Project ID
                <input type="text" class="ez-mp-pid" style="background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:3px 5px;font-size:9.5px;font-family:monospace;" />
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">VLM Speed Mode ([02])
                <select class="ez-mp-vlm-sel" style="background:#06080f;color:#38bdf8;border:1px solid #334155;border-radius:3px;padding:3px 4px;font-size:9.5px;font-weight:bold;">
                  <option value="auto">⚡ Auto (Compact Img / Full Vid)</option>
                  <option value="compact_image_only">🖼️ Compact Image VLM (~220t)</option>
                  <option value="direct_bypass">🚀 Direct Bypass (0s VLM)</option>
                  <option value="full_timeline">🎬 Full Video Timeline</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">Seed Mode
                <select class="ez-mp-seed-sel" style="background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:3px 4px;font-size:9.5px;">
                  <option value="increment">Increment (+1)</option>
                  <option value="random">Random / Scene</option>
                  <option value="fixed">Fixed Seed</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#94a3b8;">Master Stitch
                <select class="ez-mp-stitch-sel" style="background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:3px;padding:3px 4px;font-size:9.5px;">
                  <option value="micro_audio_xfade">25ms Audio Xfade</option>
                  <option value="hard_cut">Hard Cut (Exact)</option>
                  <option value="short_dissolve">0.25s Dissolve</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#34d399;grid-column:1 / span 2;">${_mpBi("Scene Transition Default (Scene N Shot 4 ➔ Scene N+1 Shot 1)", "Scene Transition Default (Scen N Shot 4 ➔ Scen N+1 Shot 1)")}
                <select class="ez-mp-cont-strat-sel" style="background:#06080f;color:#6ee7b7;border:1px solid #059669;border-radius:3px;padding:3px 4px;font-size:9.5px;font-weight:bold;">
                  <option value="auto_location">${_mpBi("🎯 Auto (Direct I2V same location · Hard Cut new location)", "🎯 Auto (Direkt I2V samma miljö · Hard Cut ny miljö)")}</option>
                  <option value="always_direct_i2v">${_mpBi("🔗 Always Direct I2V (0-Jump · last frame ➔ next Frame 0)", "🔗 Alltid Direkt I2V (0-Hopp · sista ruta ➔ nästa Frame 0)")}</option>
                  <option value="always_krea2_i2i">${_mpBi("🎨 Always Image I2I (last frame ➔ redrawn new angle)", "🎨 Alltid Bild-I2I (sista ruta ➔ omritad ny vinkel)")}</option>
                </select>
              </label>
              <label style="display:flex;flex-direction:column;gap:2px;font-size:8.5px;color:#c4b5fd;grid-column:1 / span 2;">${ezTr("mp.hg_label", "⚡ Hourglass & EZ [17] Quality / Speed")}
                <select class="ez-mp-hg-mode-sel" style="background:#06080f;color:#ddd6fe;border:1px solid #7c3aed;border-radius:3px;padding:3px 4px;font-size:9.5px;font-weight:bold;">
                  <option value="auto_smart">${ezTr("mp.hg_opt_auto_smart", "✨ Auto (Smart — Full-Res Tail + Safe EZ [17])")}</option>
                  <option value="native_quality">${ezTr("mp.hg_opt_native_quality", "💎 Max Quality (Hourglass Off · 100% Native)")}</option>
                  <option value="balanced_turbo">${ezTr("mp.hg_opt_balanced_turbo", "⚡ Balanced Turbo (Full-Res Final 25% + Face Lock)")}</option>
                  <option value="fast_draft">${ezTr("mp.hg_opt_fast_draft", "🚀 Fast Draft (EZ [17] Turbo Preview)")}</option>
                  <option value="manual_nodes">${ezTr("mp.hg_opt_manual_nodes", "🎛️ Manual (Follow [07] & [17] Nodes)")}</option>
                </select>
                <div class="ez-mp-hg-mode-desc" style="font-size:8px;color:#a5b4fc;line-height:1.35;padding:3px 5px;border-radius:3px;background:#0e0b22;border:1px solid #4c1d95;"></div>
              </label>
              <label style="display:flex;align-items:center;gap:5px;font-size:8.5px;color:#fde68a;grid-column:1 / span 2;cursor:pointer;padding-top:2px;">
                <input type="checkbox" class="ez-mp-auto-shot-sync-chk" checked />
                <span>${_mpBi("⏱️ Auto-Shots (pause/restore shots by duration &amp; [06] window — never deletes text)", "⏱️ Auto-Shots (pausa/återaktivera shots efter vald tid &amp; [06]-fönster — raderar aldrig text)")}</span>
              </label>
            </div>
            <div style="display:flex;flex-direction:column;gap:4px;background:#0c1424;padding:5px;border-radius:4px;border:1px solid #1d4ed8;">
              <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
                <span style="font-size:8.5px;color:#93c5fd;font-weight:bold;">${_mpBi("🧬 HERO PACK A (CHARACTER):", "🧬 HERO PACK A (KARAKTÄR):")}</span>
                <select class="ez-mp-hero-rp-sel" style="flex:1;min-width:110px;background:#06080f;color:#e0f2fe;border:1px solid #3b82f6;border-radius:3px;padding:3px 4px;font-size:9px;"></select>
                <button type="button" class="ez-mp-build-hero-btn" title="Encode EZ [13] Slot 1 character image once into models/refpacks/ as Pack A (without running [03–04] Image/Video)" style="background:#1d4ed8;color:#eff6ff;border:1px solid #60a5fa;border-radius:3px;padding:3px 7px;font-size:8.5px;font-weight:bold;cursor:pointer;">🧬 Build Pack A (Slot 1)</button>
              </div>
              <label style="display:flex;align-items:center;gap:5px;font-size:8.5px;color:#cbd5e1;cursor:pointer;">
                <input type="checkbox" class="ez-mp-lock-slot1-chk" checked />
                <span>${_mpBi("🔒 Slot-1 Character Chain ➔ [13] Slot 2 Face-ID (prioritizes Slot 1 over stale Slot 2 on Hard Cuts)", "🔒 Slot-1 Karaktärskedja ➔ [13] Slot 2 Face-ID (prioriterar Slot 1 över gammal Slot 2 vid Hard Cut)")}</span>
              </label>
              <label style="display:flex;align-items:center;gap:5px;font-size:8.5px;color:#6ee7b7;cursor:pointer;">
                <input type="checkbox" class="ez-mp-s1-direct-i2v-chk" />
                <span class="ez-mp-s1-direct-i2v-lbl">${_mpBi("🔗 Scene 01 Direct I2V (animate Slot 1 directly without [03–04] image redraw · 0% identity drift)", "🔗 Scen 01 Direkt I2V (animera Slot 1 direkt utan [03–04]-omritning · 0% karaktärsändring)")}</span>
              </label>
              <div class="ez-mp-slot-mismatch-warn" style="display:none;font-size:8.5px;padding:4px 6px;border-radius:3px;line-height:1.35;"></div>
            </div>
            <div style="display:flex;flex-direction:column;gap:4px;background:#071a18;padding:5px;border-radius:4px;border:1px solid #0d9488;">
              <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
                <span style="font-size:8.5px;color:#5eead4;font-weight:bold;">🎵 SUNO / AUDIO [12]:</span>
                <select class="ez-mp-bgm-mode-sel" style="flex:1;min-width:140px;background:#04100f;color:#ccfbf1;border:1px solid #14b8a6;border-radius:3px;padding:3px 4px;font-size:9px;font-weight:bold;">
                  <option value="master_stitch">${_mpBi("🎼 Master Score Post-Stitch (Recommended · Dialogue Films)", "🎼 Master Score Post-Stitch (Rekommenderad · Dialogfilm)")}</option>
                  <option value="live_ez12_per_scene">${_mpBi("🎧 Live [12] during generation (Suno / Lip-Sync · Phase-Locked Loop)", "🎧 Live [12] genom genereringen (Suno / Lip-Sync · Fas-låst loop)")}</option>
                </select>
                <label style="display:flex;align-items:center;gap:2px;font-size:8.5px;color:#99f6e4;">Vol:
                  <input type="number" class="ez-mp-bgm-db-inp" min="-48" max="0" step="1" value="-14" style="width:44px;background:#04100f;color:#5eead4;border:1px solid #14b8a6;border-radius:3px;padding:2px 3px;font-size:9px;text-align:center;" />dB
                </label>
              </div>
              <div style="display:flex;align-items:center;gap:4px;">
                <span style="font-size:8.5px;color:#99f6e4;white-space:nowrap;">Global Loop:</span>
                <select class="ez-mp-global-bgm-sel" style="flex:1;min-width:110px;background:#04100f;color:#e2e8f0;border:1px solid #0f766e;border-radius:3px;padding:3px 4px;font-size:9px;"></select>
                <button type="button" class="ez-mp-bgm-refresh-btn" title="Refresh audio loops from ComfyUI/input/audio & suno_audio" style="background:#0f766e;color:#ccfbf1;border:1px solid #14b8a6;border-radius:3px;padding:2px 7px;font-size:9px;cursor:pointer;">🔄</button>
              </div>
              <div class="ez-mp-audio-live-pill" style="font-size:8.5px;padding:3px 6px;border-radius:3px;background:#042f2e;border:1px solid #14b8a6;color:#99f6e4;">🎼 Post-Stitch Master Score — redo</div>
              <div class="ez-mp-continuity-summary" style="font-size:8.5px;padding:3px 6px;border-radius:3px;background:#0c1424;border:1px solid #3b82f6;color:#bfdbfe;line-height:1.35;">🧬 Helkaraktär + Frisyr &amp; Kläder Låst (RefPack alla 5s)</div>
            </div>
            <div class="ez-mp-cards" style="display:flex;flex-direction:column;gap:8px;min-height:220px;max-height:620px;overflow-y:auto;overflow-x:hidden;resize:vertical;padding-right:4px;"></div>
            <div style="display:flex;gap:5px;align-items:center;flex-wrap:wrap;border-top:1px solid #1e293b;padding-top:6px;">
              <button type="button" class="ez-mp-run-btn" style="flex:1;background:linear-gradient(90deg,#0284c7,#7c3aed);color:#fff;border:none;border-radius:4px;padding:7px 10px;font-size:10.5px;font-weight:bold;cursor:pointer;">▶ Run Sequence (1-Click)</button>
              <button type="button" class="ez-mp-stop-btn" style="display:none;background:#b91c1c;color:#fff;border:none;border-radius:4px;padding:7px 10px;font-size:10.5px;font-weight:bold;cursor:pointer;">⏹ Stop</button>
              <button type="button" class="ez-mp-stitch-btn" style="background:#0f766e;color:#ccfbf1;border:1px solid #14b8a6;border-radius:4px;padding:7px 10px;font-size:10px;font-weight:bold;cursor:pointer;">🎬 Stitch Master MP4</button>
            </div>
            <div class="ez-mp-status" style="font-size:9.5px;color:#7dd3fc;min-height:15px;"></div>
            <div class="ez-mp-master-box" style="display:none;flex-direction:column;gap:4px;background:#052e16;border:1px solid #22c55e;border-radius:5px;padding:5px;">
              <div style="display:flex;justify-content:space-between;align-items:center;font-size:9.5px;color:#86efac;font-weight:bold;">
                <span class="ez-mp-master-lbl">🎬 MASTER FILM READY</span>
                <a class="ez-mp-master-link" target="_blank" style="color:#38bdf8;text-decoration:underline;font-size:9px;">⬇ OPEN MP4</a>
              </div>
              <video class="ez-mp-master-vid" controls playsinline style="width:100%;max-height:240px;background:#000;border-radius:4px;"></video>
            </div>
          </div>
        `;
        forwardRightClickToNode(wrap, node);
        node._ezMpDom = wrap;
        if (typeof node.addDOMWidget === "function") {
            node.addDOMWidget("ez_multi_prompt_sequencer", "div", wrap, { serialize: false, hideOnZoom: false });
        }

        const toggleBtn = wrap.querySelector(".ez-mp-toggle-btn");
        const popoutBtn = wrap.querySelector(".ez-mp-popout-btn");
        const titleSpan = wrap.querySelector(".ez-mp-title");
        const badgeSpan = wrap.querySelector(".ez-mp-badge");
        const bodyEl = wrap.querySelector(".ez-mp-body");
        const modeSel = wrap.querySelector(".ez-mp-mode-sel");
        const addBtn = wrap.querySelector(".ez-mp-add-btn");
        const vibeBtn = wrap.querySelector(".ez-mp-vibe-btn");
        const vibeDrawer = wrap.querySelector(".ez-mp-vibe-drawer");
        const vibeTa = wrap.querySelector(".ez-mp-vibe-ta");
        const vibeCountInp = wrap.querySelector(".ez-mp-vibe-count");
        const vibeDurSel = wrap.querySelector(".ez-mp-vibe-dur");
        const vibeDlgSel = wrap.querySelector(".ez-mp-vibe-dlg");
        const vibeInsertSel = wrap.querySelector(".ez-mp-vibe-insert");
        const vibeApply = wrap.querySelector(".ez-mp-vibe-apply");
        const vibeCancel = wrap.querySelector(".ez-mp-vibe-cancel");
        const pasteBtn = wrap.querySelector(".ez-mp-paste-btn");
        const from02Btn = wrap.querySelector(".ez-mp-from02-btn");
        const pasteDrawer = wrap.querySelector(".ez-mp-paste-drawer");
        const pasteTa = wrap.querySelector(".ez-mp-paste-ta");
        const pasteApply = wrap.querySelector(".ez-mp-paste-apply");
        const pasteCancel = wrap.querySelector(".ez-mp-paste-cancel");
        const importBtn = wrap.querySelector(".ez-mp-import-btn");
        const exportBtn = wrap.querySelector(".ez-mp-export-btn");
        const clearBtn = wrap.querySelector(".ez-mp-clear-btn");
        const pidInp = wrap.querySelector(".ez-mp-pid");
        const vlmSel = wrap.querySelector(".ez-mp-vlm-sel");
        const seedSel = wrap.querySelector(".ez-mp-seed-sel");
        const stitchSel = wrap.querySelector(".ez-mp-stitch-sel");
        const contStratSel = wrap.querySelector(".ez-mp-cont-strat-sel");
        const hgModeSel = wrap.querySelector(".ez-mp-hg-mode-sel");
        const hgModeDesc = wrap.querySelector(".ez-mp-hg-mode-desc");
        const autoShotSyncChk = wrap.querySelector(".ez-mp-auto-shot-sync-chk");
        const heroRpSel = wrap.querySelector(".ez-mp-hero-rp-sel");
        const buildHeroBtn = wrap.querySelector(".ez-mp-build-hero-btn");
        const lockSlot1Chk = wrap.querySelector(".ez-mp-lock-slot1-chk");
        const s1DirectI2VChk = wrap.querySelector(".ez-mp-s1-direct-i2v-chk");
        const s1DirectI2VLbl = wrap.querySelector(".ez-mp-s1-direct-i2v-lbl");
        const slotMismatchWarn = wrap.querySelector(".ez-mp-slot-mismatch-warn");
        const bgmModeSel = wrap.querySelector(".ez-mp-bgm-mode-sel");
        const bgmDbInp = wrap.querySelector(".ez-mp-bgm-db-inp");
        const globalBgmSel = wrap.querySelector(".ez-mp-global-bgm-sel");
        const bgmRefreshBtn = wrap.querySelector(".ez-mp-bgm-refresh-btn");
        const audioLivePill = wrap.querySelector(".ez-mp-audio-live-pill");
        const continuitySummaryEl = wrap.querySelector(".ez-mp-continuity-summary");
        const cardsBox = wrap.querySelector(".ez-mp-cards");
        const runBtn = wrap.querySelector(".ez-mp-run-btn");
        const stopBtn = wrap.querySelector(".ez-mp-stop-btn");
        const stitchBtn = wrap.querySelector(".ez-mp-stitch-btn");
        const statusEl = wrap.querySelector(".ez-mp-status");
        const masterBox = wrap.querySelector(".ez-mp-master-box");
        const masterLbl = wrap.querySelector(".ez-mp-master-lbl");
        const masterLink = wrap.querySelector(".ez-mp-master-link");
        const masterVid = wrap.querySelector(".ez-mp-master-vid");

        let studioModalCtx = null;
        let lastStatusState = { msg: "", color: "#7dd3fc" };

        const ezInspectNode12AudioMode = () => {
            const n12 = ezFindSiblingNodeByBaseType(node, "EZCinematrixSunoMusicVideoStudio");
            if (!n12 || !Array.isArray(n12.widgets)) {
                return { hasNode: false, active: false, isBypass: false, isVocalLipsync: false, isInstrumental: false, perfMode: "", sourceMode: "", trackShort: "" };
            }
            const getW = (name) => {
                const w = n12.widgets.find(x => x && x.name === name);
                return w ? w.value : undefined;
            };
            const srcMode = String(getW("source_mode") || "").trim();
            const srcLow = srcMode.toLowerCase();
            const perfMode = String(getW("performance_mode") || "").trim();
            const perfLow = perfMode.toLowerCase();
            const instOnly = Boolean(getW("instrumental_only"));
            const isBypass = srcLow.startsWith("bypass");
            const customP = String(getW("custom_audio_path") || "").trim();
            const locF = String(getW("local_audio_file") || "").trim();
            const locFolder = String(getW("local_audio_folder") || "").trim();
            const sunoUrl = String(getW("suno_song_url_or_id") || "").trim();
            const isShiftedFolder = /^(?:concatenate all clips|single clip|off \(|auto \()/i.test(locFolder);
            const spName = String(getW("sound_pack_name") || "").trim();
            const hasLinkedAudioIn = Boolean(
                Array.isArray(n12.inputs)
                && n12.inputs.some(inp => inp && /audio/i.test(String(inp.name || "")) && inp.link != null)
            );
            const hasSource = !isBypass && (
                (customP && !/^none/i.test(customP) && !customP.startsWith("("))
                || (locF && !/^none/i.test(locF) && !locF.startsWith("("))
                || (locFolder && !/^none/i.test(locFolder) && !locFolder.startsWith("(") && !isShiftedFolder)
                || Boolean(sunoUrl)
                || /suno[\s_-]*api|ace[-_\s]*step/i.test(srcMode)
                || (spName && !/^none/i.test(spName))
                || hasLinkedAudioIn
                || Boolean(String(n12._ezCachedSunoAudioPath || "").trim())
            );
            const isBgmOrDancePerf = perfLow.startsWith("cinematic_story_soundtrack") || perfLow.startsWith("rhythm_and_dance");
            const isExplicitVocalPerf = perfLow.startsWith("lead_vocal_lipsync") || perfLow.startsWith("spoken_word");
            const trackShort = (customP && !/^none/i.test(customP))
                ? customP.split(/[\\/]/).pop()
                : ((locF && !/^none/i.test(locF) && !locF.startsWith("("))
                    ? locF
                    : (sunoUrl ? "Suno URL" : (srcMode.split("(")[0].trim() || "[12]")));
            const trackProbe = `${customP} ${locF} ${trackShort}`.toLowerCase();
            const looksLikeAmbientOrBgmFile = /(?:^|[^a-z])(?:ambient|synth|bgm|instrumental|underscore|soundtrack|score|drone|pad|atmos|ost|loop|backing)(?:[^a-z]|$)/i.test(trackProbe);
            const cachedVocalMeta = Boolean(
                n12._ezLastSunoMeta
                && n12._ezLastSunoMeta.wants_lipsync === true
                && !n12._ezLastSunoMeta.instrumental_only
            );
            // ONLY trigger Vocal Lip-Sync override when user explicitly chose Vocal/Spoken mode (or verified vocal metadata)
            // and NEVER on Auto-Detect + ambient/synth background music files!
            const isVocalLipsync = Boolean(
                hasSource
                && (!instOnly)
                && (!isBgmOrDancePerf)
                && (!looksLikeAmbientOrBgmFile)
                && (isExplicitVocalPerf || cachedVocalMeta)
            );
            const isInstrumental = Boolean(hasSource && !isVocalLipsync);
            return {
                hasNode: true,
                active: hasSource,
                isBypass,
                isVocalLipsync,
                isInstrumental,
                looksLikeAmbientOrBgmFile,
                perfMode,
                sourceMode: srcMode,
                trackShort,
            };
        };

        const ezDescribeHourglassPipelineMode = (rawMode) => {
            const m = String(rawMode || "auto_smart").toLowerCase();
            if (m === "native_quality") {
                return {
                    text: ezTr(
                        "mp.hg_desc_native_quality",
                        "💎 100% Native Full-Res on every step (Hourglass OFF) & blocks EZ [17] Draft downgrade. Maximum micro-detail in close-ups."
                    ),
                    bg: "#081c2b", bd: "#0284c7", fg: "#bae6fd",
                };
            }
            if (m === "balanced_turbo") {
                return {
                    text: ezTr(
                        "mp.hg_desc_balanced_turbo",
                        "⚡ Faster middle blocks with Face/Mouth Lock + 100% full-res final 25% steps & strict RoPE guard. EZ [17] Draft blocked."
                    ),
                    bg: "#161036", bd: "#7c3aed", fg: "#ddd6fe",
                };
            }
            if (m === "fast_draft") {
                return {
                    text: ezTr(
                        "mp.hg_desc_fast_draft",
                        "🚀 Fastest preview mode (Hourglass Max Speed / EZ [17] Turbo Draft). Great for quick timing checks before final render."
                    ),
                    bg: "#2e1606", bd: "#f97316", fg: "#fed7aa",
                };
            }
            if (m === "manual_nodes") {
                return {
                    text: ezTr(
                        "mp.hg_desc_manual_nodes",
                        "🎛️ Sequencer leaves EZ [07] Hourglass and EZ [17] Execution Mode untouched — your direct node settings control everything."
                    ),
                    bg: "#111827", bd: "#475569", fg: "#cbd5e1",
                };
            }
            return {
                text: ezTr(
                    "mp.hg_desc_auto_smart",
                    "✨ Smart Auto: protects final movies from EZ [17] Draft downgrade, uses Balanced Hourglass with full-res final steps & strict RoPE fail-open."
                ),
                bg: "#0e0b22", bd: "#7c3aed", fg: "#c4b5fd",
            };
        };

        const ezInspectSlot1VsSlot2Mismatch = () => {
            const n13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
            if (!n13 || !Array.isArray(n13.widgets)) {
                return { mismatch: false, slot1: "", slot2: "", slot1Short: "", slot2Short: "" };
            }
            const s1 = String((n13.widgets.find(w => w && w.name === "slot1_master_image") || {}).value || "").trim();
            const s2 = String((n13.widgets.find(w => w && w.name === "slot2_person_image") || {}).value || "").trim();
            const valid1 = Boolean(s1 && !/^none$/i.test(s1));
            const valid2 = Boolean(s2 && !/^none$/i.test(s2));
            const mismatch = Boolean(valid1 && valid2 && s1 !== s2);
            return {
                mismatch,
                slot1: valid1 ? s1 : "",
                slot2: valid2 ? s2 : "",
                slot1Short: valid1 ? s1.split(/[\\/]/).pop() : "",
                slot2Short: valid2 ? s2.split(/[\\/]/).pop() : "",
            };
        };

        const ezApplySlotMismatchBanner = (el, info, chainEnabled) => {
            if (!el) return;
            if (!info || !info.mismatch) {
                el.style.display = "none";
                el.textContent = "";
                return;
            }
            el.style.display = "block";
            if (chainEnabled) {
                el.style.background = "#291b05";
                el.style.border = "1px solid #f59e0b";
                el.style.color = "#fde68a";
                const tpl = ezTr(
                    "mp.slot_mismatch_locked",
                    "⚠️ EZ [13] Slot 1 ({s1}) ≠ Slot 2 ({s2}). Slot-1 Character Chain is ON and will prioritize Slot 1 on Hard Cuts (restoring Slot 2 after)."
                );
                el.textContent = tpl.replace("{s1}", info.slot1Short).replace("{s2}", info.slot2Short);
            } else {
                el.style.background = "#3b0a0a";
                el.style.border = "1px solid #ef4444";
                el.style.color = "#fecaca";
                const tpl = ezTr(
                    "mp.slot_mismatch_unlocked",
                    "🚨 EZ [13] Slot 1 ({s1}) ≠ Slot 2 ({s2})! Enable Slot-1 Character Chain or match them so Hard Cuts do not change hair/identity!"
                );
                el.textContent = tpl.replace("{s1}", info.slot1Short).replace("{s2}", info.slot2Short);
            }
        };

        const EZ_MP_FLASHBACK_SHIFT_RE = /\b(?:flashback|memory\s+sequence|in\s+(?:her|his|their|a)\s+memory|childhood\s+memory|minnessekvens|minnesbild|tillbakablick|dream\s+sequence|drömsekvens|(?:years?|months?|weeks?|days?)\s+(?:earlier|later|ago|before|after)|(?:år|månader|veckor|dagar)\s+(?:tidigare|senare|sedan)|next\s+(?:morning|day|evening)|nästa\s+(?:morgon|dag)|as\s+a\s+(?:child|teenager)|(?:younger|older)\s+version|som\s+barn)\b/i;
        const EZ_MP_HAIR_SHIFT_RE = /\b(?:cuts?\s+(?:her|his|their)\s+hair|new\s+haircut|new\s+hairstyle|short\s+bob|pixie\s+cut|shaved\s+head|hair\s+(?:tied|pulled)\s+(?:up|back)|ponytail|messy\s+bun|dyes?\s+(?:her|his|their)\s+hair|klipper\s+håret|ny\s+frisyr|uppsatt\s+hår|hästsvans|kort\s+hår)\b/i;
        const EZ_MP_WARDROBE_SHIFT_RE = /\b(?:nude|naked|unclothed|undressed|avklädd|naken|utan\s+kläder|klädbyte|byter\s+kläder|byter\s+om\s+till|changes?\s+into|now\s+wearing|dressed\s+in\s+(?:a|an)\s+|new\s+outfit|different\s+outfit|pyjamas|pajamas|bathrobe|morgonrock|lingerie|bikini|swimsuit|showering|in\s+the\s+shower|bathtub)\b/i;

        const ezAnalyzeSceneAudioAndContinuity = (sc, scIdx = 0) => {
            const p = String((sc && sc.prompt) || "");
            const shotMatches = [...p.matchAll(/(?:^|\n)\s*\[\s*shot\s*\d+\s*\](?:\s*[:\-])?/gi)];
            let vocalWins = 0;
            let silentWins = 0;
            if (shotMatches.length > 0) {
                for (let i = 0; i < shotMatches.length; i++) {
                    const sStart = shotMatches[i].index + shotMatches[i][0].length;
                    const sEnd = (i + 1 < shotMatches.length) ? shotMatches[i + 1].index : p.length;
                    const body = p.slice(sStart, sEnd);
                    if (EZ_MP_DIALOGUE_CUE_RE.test(body)) vocalWins += 1;
                    else silentWins += 1;
                }
            } else if (Number.isFinite(Number(sc && sc.vocal_shot_count)) && Number.isFinite(Number(sc && sc.silent_shot_count)) && (Number(sc.vocal_shot_count) + Number(sc.silent_shot_count) > 0)) {
                vocalWins = Number(sc.vocal_shot_count);
                silentWins = Number(sc.silent_shot_count);
            } else {
                const estW = Math.max(1, Math.round((Number(sc && sc.duration_sec) || 10) / 5));
                const hasD = Boolean((sc && sc.has_dialogue) || EZ_MP_DIALOGUE_CUE_RE.test(p));
                vocalWins = hasD ? estW : 0;
                silentWins = hasD ? 0 : estW;
            }
            const isStandalone = String((sc && sc.continuity_mode) || "") === "standalone";
            const charOff = Boolean(sc && sc.refpack_roles && sc.refpack_roles.character === false);
            const outfitOff = Boolean(sc && sc.refpack_roles && sc.refpack_roles.outfit === false);
            const isFlashback = (scIdx > 0) && (Boolean(sc && sc.continuity_shift_reason === "flashback_memory") || EZ_MP_FLASHBACK_SHIFT_RE.test(p));
            const isHairShift = Boolean(sc && sc.relax_hair) || ((scIdx > 0) && EZ_MP_HAIR_SHIFT_RE.test(p));
            const isWardrobeShift = outfitOff || Boolean(sc && sc.relax_wardrobe) || ((scIdx > 0) && EZ_MP_WARDROBE_SHIFT_RE.test(p));
            const shiftDetected = Boolean(!isStandalone && (charOff || isFlashback || isHairShift || isWardrobeShift));
            const storyTimelineLock = Boolean(!isStandalone && !shiftDetected);
            const reason = isStandalone
                ? "standalone"
                : (charOff ? "character_unlocked" : (isFlashback ? "flashback_memory" : (isWardrobeShift && isHairShift ? "wardrobe_and_hair_change" : (isWardrobeShift ? "wardrobe_change" : (isHairShift ? "hair_change" : "same_timeline")))));
            return { vocalWins, silentWins, charOff, outfitOff, isFlashback, isHairShift, isWardrobeShift, shiftDetected, storyTimelineLock, reason };
        };

        const ezComputeAudioLivePillInfo = (st) => {
            const n12Info = ezInspectNode12AudioMode();
            const rawMode = String((st && st.bgm_routing_mode) || "master_stitch").toLowerCase();
            const activeScenes = (st && Array.isArray(st.scenes) ? st.scenes : []).filter(s => s && s.enabled !== false && String(s.prompt || "").trim());
            let totalSilentWins = 0;
            let totalVocalWins = 0;
            activeScenes.forEach((sc, idx) => {
                const a = ezAnalyzeSceneAudioAndContinuity(sc, idx);
                totalSilentWins += a.silentWins;
                totalVocalWins += a.vocalWins;
            });
            const silentTag = totalSilentWins > 0
                ? ezTr("mp.audio_silent_beats_tag", " · 🔇 {n} silent 5s beat(s) speech-muted (SFX kept)").replace("{n}", String(totalSilentWins))
                : "";
            if (n12Info.isVocalLipsync) {
                return {
                    text: _mpBi(
                        `🎤 LIP-SYNC LIVE [12] ACTIVE (${n12Info.trackShort}) — [12] runs live through generation (protected from post-stitch bypass)`,
                        `🎤 LIP-SYNC LIVE [12] AKTIV (${n12Info.trackShort}) — [12] körs live genom hela genereringen (skyddad mot post-stitch bypass)`
                    ),
                    bg: "#3b0764",
                    bd: "#e879f9",
                    fg: "#f5d0fe",
                    badgeText: "🎤 LIP-SYNC LIVE [12]",
                };
            }
            if (rawMode === "live_ez12_per_scene") {
                const srcTag = n12Info.active
                    ? _mpBi(`${n12Info.trackShort} · phase-locked loop + H3 voice & SFX preserved`, `${n12Info.trackShort} · fas-låst loop + H3-röst & SFX bevarade`)
                    : (n12Info.isBypass
                        ? _mpBi("[12] is in Bypass — no BGM applied", "[12] är i Bypass — inget BGM läggs på")
                        : _mpBi("ready · select audio/Suno in [12]", "redo · välj ljudfil/Suno i [12]"));
                return {
                    text: _mpBi(
                        `🎧 LIVE [12] UNDERLAY (${srcTag}) — H3 dialogue & physical SFX mixed over BGM${silentTag}`,
                        `🎧 LIVE [12] UNDERLAY (${srcTag}) — H3-dialog & fysiska SFX mixas över BGM${silentTag}`
                    ),
                    bg: "#042f2e",
                    bd: "#14b8a6",
                    fg: "#99f6e4",
                    badgeText: "🎧 LIVE [12] SCORE",
                };
            }
            return {
                text: `${ezTr(
                    "mp.audio_post_stitch_clean_sfx",
                    "🧹 POST-STITCH CLEAN DIALOGUE + PHYSICAL SFX KEPT — Heavy anti-music/drone filter active; Stitch adds unbroken BGM"
                )}${silentTag}`,
                bg: "#062c1c",
                bd: "#10b981",
                fg: "#a7f3d0",
                badgeText: "🧹 POST-STITCH + SFX",
            };
        };

        const ezComputeContinuitySummaryInfo = (st) => {
            const chainOn = !st || st.lock_slot1_character_chain !== false;
            const activeScenes = (st && Array.isArray(st.scenes) ? st.scenes : []).filter(s => s && s.enabled !== false && String(s.prompt || "").trim());
            let shiftCount = 0;
            activeScenes.forEach((sc, idx) => {
                if (ezAnalyzeSceneAudioAndContinuity(sc, idx).shiftDetected) shiftCount += 1;
            });
            if (!chainOn) {
                return {
                    text: ezTr(
                        "mp.char_summary_chain_off",
                        "⚠️ Slot-1 Character Chain is OFF — enable to anchor full hero image (hair, eyes & outfit) as RefPack across all 5s windows."
                    ),
                    bg: "#2b1906",
                    bd: "#f59e0b",
                    fg: "#fde68a",
                };
            }
            const baseTxt = ezTr(
                "mp.char_summary_locked_all5s",
                "🧬 FULL CHARACTER + HAIR & OUTFIT LOCKED (Hero RefPack across all 5s windows · auto-relaxes only on flashbacks/prompted changes)"
            );
            const shiftExtra = shiftCount > 0
                ? ezTr("mp.char_summary_shift_count", " · 🎞️ {n} scene(s) flashback/outfit shift detected").replace("{n}", String(shiftCount))
                : "";
            return {
                text: `${baseTxt}${shiftExtra}`,
                bg: "#0c182f",
                bd: "#3b82f6",
                fg: "#bfdbfe",
            };
        };

        const ezApplyAudioLivePill = (el, info) => {
            if (!el || !info) return;
            el.textContent = info.text;
            el.style.background = info.bg;
            el.style.borderColor = info.bd;
            el.style.color = info.fg;
        };

        const setStatus = (msg, color = "#7dd3fc") => {
            lastStatusState = { msg, color };
            if (statusEl) { statusEl.textContent = msg; statusEl.style.color = color; }
            if (studioModalCtx && studioModalCtx.statusEl) {
                studioModalCtx.statusEl.textContent = msg;
                studioModalCtx.statusEl.style.color = color;
            }
        };

        const showMasterVideo = (res) => {
            if (!res || !res.filename) return;
            try {
                const url = buildViewUrl(res.filename, res.subfolder || "", res.type || "output");
                const lblTxt = `🎬 MASTER READY (${res.clip_count || 1} scenes · ${res.total_duration_sec || "?"}s)`;
                if (masterBox) masterBox.style.display = "flex";
                if (masterLbl) masterLbl.textContent = lblTxt;
                if (masterLink) masterLink.href = url;
                if (masterVid) masterVid.src = url;
                if (studioModalCtx && studioModalCtx.masterBox) {
                    studioModalCtx.masterBox.style.display = "flex";
                    if (studioModalCtx.masterLbl) studioModalCtx.masterLbl.textContent = lblTxt;
                    if (studioModalCtx.masterLink) studioModalCtx.masterLink.href = url;
                    if (studioModalCtx.masterVid && studioModalCtx.masterVid.src !== url) studioModalCtx.masterVid.src = url;
                }
            } catch (err) {
                console.warn("[EZ Sequencer] showMasterVideo skipped:", err);
            }
        };

        const syncRunButtonsUi = (isRunning) => {
            if (runBtn) runBtn.style.display = isRunning ? "none" : "inline-block";
            if (stopBtn) stopBtn.style.display = isRunning ? "inline-block" : "none";
            if (studioModalCtx && studioModalCtx.runBtn) {
                studioModalCtx.runBtn.style.display = isRunning ? "none" : "inline-block";
            }
            if (studioModalCtx && studioModalCtx.stopBtn) {
                studioModalCtx.stopBtn.style.display = isRunning ? "inline-block" : "none";
            }
        };

        const updateHeaderLocaleAndBadge = () => {
            const st = node._ezMpState || makeDefaultState();
            const enCount = (st.scenes || []).filter(s => s && s.enabled !== false && String(s.prompt || "").trim()).length;
            const totalCount = (st.scenes || []).length;
            const totalSec = (st.scenes || []).filter(s => s && s.enabled !== false).reduce((a, s) => a + (Number(s.duration_sec) || 10), 0);
            if (titleSpan) titleSpan.textContent = ezTr("mp.drawer_title", "📋 MULTI-PROMPT & SCENE SEQUENCER");
            if (addBtn) addBtn.textContent = ezTr("mp.add_scene", "+ Add Scene");
            if (pasteBtn) pasteBtn.textContent = ezTr("mp.paste_list", "📋 Paste List");
            if (runBtn) runBtn.textContent = ezTr("mp.run_seq", "▶ Run Sequence (1-Click)");
            if (stopBtn) stopBtn.textContent = ezTr("mp.stop_seq", "⏹ Stop");
            if (stitchBtn) stitchBtn.textContent = ezTr("mp.stitch_master", "🎬 Stitch Master MP4");
            if (importBtn) importBtn.textContent = ezTr("mp.import_json", "📂 Import");
            if (exportBtn) exportBtn.textContent = ezTr("mp.export_json", "💾 Export");
            if (modeSel && modeSel.options.length >= 2) {
                modeSel.options[0].textContent = ezTr("mp.mode_image", "🖼️ Image Batch");
                modeSel.options[1].textContent = ezTr("mp.mode_video", "🎬 Long-Film Video");
            }
            const modeTag = st.mode === "video_movie" ? "VIDEO" : "IMAGE";
            const vlmTag = st.vlm_compile_mode === "direct_bypass" ? " · 0s VLM" : (st.vlm_compile_mode === "compact_image_only" ? " · COMPACT" : "");
            const badgeTxt = totalCount > 0 ? `⚡ ${enCount}/${totalCount} · ${Math.round(totalSec)}s · ${modeTag}${vlmTag}` : "0 SCENES";
            if (badgeSpan) {
                badgeSpan.textContent = badgeTxt;
                badgeSpan.style.background = enCount >= 2 ? "#064e3b" : "#0c4a6e";
                badgeSpan.style.color = enCount >= 2 ? "#34d399" : "#7dd3fc";
            }
            const pillInfo = ezComputeAudioLivePillInfo(st);
            const contSummaryInfo = ezComputeContinuitySummaryInfo(st);
            ezApplyAudioLivePill(audioLivePill, pillInfo);
            ezApplyAudioLivePill(continuitySummaryEl, contSummaryInfo);
            if (studioModalCtx) {
                if (studioModalCtx.badgeSpan) studioModalCtx.badgeSpan.textContent = badgeTxt;
                if (studioModalCtx.audioBadgeSpan) {
                    studioModalCtx.audioBadgeSpan.textContent = pillInfo.badgeText;
                    studioModalCtx.audioBadgeSpan.style.background = pillInfo.bg;
                    studioModalCtx.audioBadgeSpan.style.borderColor = pillInfo.bd;
                    studioModalCtx.audioBadgeSpan.style.color = pillInfo.fg;
                }
                ezApplyAudioLivePill(studioModalCtx.audioLivePill, pillInfo);
                ezApplyAudioLivePill(studioModalCtx.continuitySummaryEl, contSummaryInfo);
            }
        };

        const ezResolveSlot1HeroCharacterImage = () => ezResolveSlot1HeroCharacterImageForNode(node);

        const ezAutoSyncScene01DirectI2V = (stObj) => {
            if (!stObj || EZ_MULTI_PROMPT_RUNNER_STATE.running) return false;
            if (stObj.mode !== "video_movie" || stObj.s1_direct_i2v_manual_override) return false;
            if (!Array.isArray(stObj.scenes) || stObj.scenes.length === 0 || !stObj.scenes[0]) return false;
            if (stObj.scenes[0].continuity_mode === "start" && ezHasCleanSlot1ImageForNode(node)) {
                stObj.scenes[0].continuity_mode = "seamless_i2v_direct";
                return true;
            }
            return false;
        };

        const ezGetActiveImageModelInfo = () => ezResolveActiveImageModelInfoForNode(node);

        const ezSyncDynamicImageModelLabels = () => {
            const mInfo = ezGetActiveImageModelInfo();
            const imgLbl = mInfo.label || "Image [03–04]";
            const fileTip = mInfo.filename ? ` (${mInfo.filename})` : "";
            const updateOpt = (selEl, isCompact) => {
                if (!selEl) return;
                const opt = Array.from(selEl.options || []).find(o => o && o.value === "always_krea2_i2i");
                if (opt) {
                    opt.textContent = isCompact
                        ? _mpBi(`🎨 Always ${imgLbl} I2I`, `🎨 Alltid ${imgLbl} I2I`)
                        : _mpBi(`🎨 Always ${imgLbl} I2I (last frame ➔ redrawn new angle)`, `🎨 Alltid ${imgLbl} I2I (sista ruta ➔ omritad ny vinkel)`);
                    opt.title = `${imgLbl}${fileTip}`;
                }
            };
            updateOpt(contStratSel, false);
            if (studioModalCtx && studioModalCtx.contStratSel) updateOpt(studioModalCtx.contStratSel, true);
            if (s1DirectI2VLbl) {
                s1DirectI2VLbl.textContent = _mpBi(
                    `🔗 Scene 01 Direct I2V (animate Slot 1 directly without ${imgLbl} redraw · 0% identity drift)`,
                    `🔗 Scen 01 Direkt I2V (animera Slot 1 direkt utan ${imgLbl}-omritning · 0% karaktärsändring)`
                );
                s1DirectI2VLbl.title = `${imgLbl}${fileTip}`;
            }
            if (buildHeroBtn) {
                buildHeroBtn.title = `Encode EZ [13] Slot 1 character image once into models/refpacks/ as Pack A (without running ${imgLbl}/Video)`;
            }
            return mInfo;
        };

        const ezResolveNode12DefaultAudio = (overrideBgmPath = "") => {
            const ov = String(overrideBgmPath || "").trim();
            if (ov && !/^none/i.test(ov)) return ov;
            const n12 = ezFindSiblingNodeByBaseType(node, "EZCinematrixSunoMusicVideoStudio");
            if (n12 && Array.isArray(n12.widgets)) {
                const wSrc12 = n12.widgets.find(w => w && w.name === "source_mode");
                const src12Low = wSrc12 ? String(wSrc12.value || "").trim().toLowerCase() : "";
                if (src12Low.startsWith("bypass")) return "";
                const customP = String((n12.widgets.find(w => w && w.name === "custom_audio_path") || {}).value || "").trim();
                if (customP && customP.toLowerCase() !== "none" && !customP.startsWith("(")) return customP;
                const locF = String((n12.widgets.find(w => w && w.name === "local_audio_file") || {}).value || "").trim();
                if (locF && !/^none/i.test(locF) && !locF.startsWith("(")) return locF;
                const cachedPersistent = String(n12._ezCachedSunoAudioPath || "").trim();
                if (cachedPersistent && !/^none/i.test(cachedPersistent)) return cachedPersistent;
                const lastMeta = n12._ezLastSunoMeta;
                if (lastMeta && !lastMeta.suno_bypassed) {
                    const cachedPath = String(lastMeta.audio_path || lastMeta.source_audio_path || lastMeta.master_wav_path || lastMeta.filename || "").trim();
                    if (cachedPath && !/^none/i.test(cachedPath)) return cachedPath;
                }
                const locFolder = String((n12.widgets.find(w => w && w.name === "local_audio_folder") || {}).value || "").trim();
                const locFolderLow = locFolder.toLowerCase();
                const isShiftedFolderEnum = locFolderLow.startsWith("concatenate all clips")
                    || locFolderLow.startsWith("single clip")
                    || locFolderLow.startsWith("off (")
                    || locFolderLow.startsWith("auto (");
                if (locFolder && !/^none/i.test(locFolder) && !locFolder.startsWith("(") && !isShiftedFolderEnum) return locFolder;
            }
            return "";
        };

        const ezSceneUsesFollowNode12Bgm = (st, sc) => {
            const rawScene = String((sc && sc.bgm_loop_file) || "Follow Global").trim();
            const lowScene = rawScene.toLowerCase();
            if (["none", "off", "silent", "mute", "tyst"].includes(lowScene)) return false;
            let chosen = rawScene;
            if (!chosen || lowScene === "follow global" || lowScene === "global" || lowScene === "default") {
                chosen = String((st && st.global_bgm_loop) || "Follow [12]").trim();
            }
            const lowChosen = chosen.toLowerCase();
            return (lowChosen === "follow [12]" || lowChosen === "follow_12" || lowChosen === "suno_12");
        };

        const ezPreResolveNode12BgmForMasterStitch = async (st) => {
            const n12 = ezFindSiblingNodeByBaseType(node, "EZCinematrixSunoMusicVideoStudio");
            const anyFollow12 = (st && Array.isArray(st.scenes) ? st.scenes : []).some(
                s => s && s.enabled !== false && ezSceneUsesFollowNode12Bgm(st, s)
            );
            if (!anyFollow12) return "";
            if (!n12 || !Array.isArray(n12.widgets)) {
                return String((st && st.bgm_audio_path) || "").trim();
            }
            const get12Raw = (name) => {
                const w = n12.widgets.find(x => x && x.name === name);
                return w ? w.value : undefined;
            };
            const get12 = (name) => String(get12Raw(name) || "").trim();
            const srcMode12 = get12("source_mode");
            if (srcMode12.toLowerCase().startsWith("bypass")) return "";
            const customP = get12("custom_audio_path");
            const locF = get12("local_audio_file");
            const locFolder = get12("local_audio_folder");
            const sunoUrl = get12("suno_song_url_or_id");
            const totalSeqDur = (st && Array.isArray(st.scenes) ? st.scenes : [])
                .filter(s => s && s.enabled !== false)
                .reduce((acc, s) => acc + Math.max(2, Number(s.duration_sec || 10)), 0);
            try {
                setStatus(_mpBi("🎵 Preparing and locking Suno [12] background music for Master Stitch...", "🎵 Förbereder och låser Suno [12]-bakgrundsmusik för Master Stitch..."), "#38bdf8");
                const r = await api.fetchApi("/ez_cinematrix/multi_prompt/resolve_suno_bgm", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        source_mode: srcMode12,
                        custom_audio_path: customP,
                        local_audio_file: locF,
                        local_audio_folder: locFolder,
                        suno_song_url_or_id: sunoUrl,
                        suno_api_base_url: get12("suno_api_endpoint") || get12("suno_api_base_url"),
                        suno_api_key: get12("suno_api_key"),
                        song_style_tags: get12("song_style_tags"),
                        lyrics_or_prompt: get12("lyrics_or_prompt"),
                        instrumental_only: get12Raw("instrumental_only") !== false,
                        acestep_backend_mode: get12("acestep_backend_mode"),
                        acestep_checkpoint: get12("acestep_checkpoint"),
                        acestep_lora_name: get12("acestep_lora_name"),
                        acestep_lora_strength: Number.isFinite(Number(get12Raw("acestep_lora_strength"))) ? Number(get12Raw("acestep_lora_strength")) : 0.85,
                        custom_duration_sec: Math.max(20, Math.min(180, totalSeqDur || 30)),
                    }),
                });
                const d = await r.json();
                if (r.ok && d && d.status === "ok" && d.audio_path) {
                    n12._ezCachedSunoAudioPath = String(d.audio_path).trim();
                    st.bgm_audio_path = n12._ezCachedSunoAudioPath;
                    persistState(st);
                    return n12._ezCachedSunoAudioPath;
                }
            } catch (e) {}
            return ezResolveNode12DefaultAudio() || String((st && st.bgm_audio_path) || "").trim();
        };

        const ezResolveNode12BgmVolumeDb = () => {
            const n12 = ezFindSiblingNodeByBaseType(node, "EZCinematrixSunoMusicVideoStudio");
            if (n12 && Array.isArray(n12.widgets)) {
                const wVol = n12.widgets.find(w => w && w.name === "bgm_underlay_volume_db");
                if (wVol !== undefined && wVol !== null && Number.isFinite(Number(wVol.value))) {
                    return Number(wVol.value);
                }
            }
            return null;
        };

        const ezResolveSceneEffectiveBgm = (st, sc, overrideBgmPath = "") => {
            const rawScene = String((sc && sc.bgm_loop_file) || "Follow Global").trim();
            const lowScene = rawScene.toLowerCase();
            if (["none", "off", "silent", "mute", "tyst"].includes(lowScene)) return "";
            let chosen = rawScene;
            if (!chosen || lowScene === "follow global" || lowScene === "global" || lowScene === "default") {
                chosen = String((st && st.global_bgm_loop) || "Follow [12]").trim();
            }
            const lowChosen = chosen.toLowerCase();
            if (!chosen || ["none", "off", "silent", "mute", "tyst"].includes(lowChosen)) return "";
            if (lowChosen === "follow [12]" || lowChosen === "follow_12" || lowChosen === "suno_12") {
                return ezResolveNode12DefaultAudio(overrideBgmPath) || String((st && st.bgm_audio_path) || "").trim();
            }
            return chosen;
        };

        const ezHasAnyActiveSequenceBgm = (st, overrideBgmPath = "") => {
            return (st && Array.isArray(st.scenes) ? st.scenes : []).some(s =>
                s && s.enabled !== false && Boolean(ezResolveSceneEffectiveBgm(st, s, overrideBgmPath))
            );
        };

        const ezIsSequencerFreemium = () => detectEzNodeEdition(node) === "FREEMIUM";

        const ezListComfyInputImagesForCharBank = () => {
            const imgs = new Set();
            const n13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
            const n01 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCanvasIngest");
            const collectFromW = (nd, wName) => {
                if (!nd || !Array.isArray(nd.widgets)) return;
                const w = nd.widgets.find(x => x && x.name === wName);
                const vals = (w && w.options && Array.isArray(w.options.values)) ? w.options.values : [];
                vals.forEach(v => {
                    const s = String(v || "").trim();
                    if (s && s.toLowerCase() !== "none") imgs.add(s);
                });
            };
            collectFromW(n13, "slot2_person_image");
            collectFromW(n13, "slot1_master_image");
            collectFromW(n01, "source_image");
            return Array.from(imgs);
        };

        const ezSplitInputRelPath = (rawRel) => {
            const clean = String(rawRel || "").trim().replace(/\\/g, "/");
            const idx = clean.lastIndexOf("/");
            return {
                name: clean,
                subfolder: idx >= 0 ? clean.slice(0, idx) : "",
                filename: idx >= 0 ? clean.slice(idx + 1) : clean,
            };
        };

        const ezGetSlot1StartImageName = () => {
            const n13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
            const n01 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCanvasIngest");
            const readW = (nd, wName) => {
                if (!nd || !Array.isArray(nd.widgets)) return "";
                const w = nd.widgets.find(x => x && x.name === wName);
                const val = String((w && w.value) || "").trim();
                return (val && val.toLowerCase() !== "none") ? val : "";
            };
            return readW(n13, "slot1_master_image") || readW(n01, "source_image") || "";
        };

        const ezCreateThumbFallbackSvg = (labelTxt = "") => {
            const wrap = document.createElement("div");
            wrap.style.cssText = "width:100%;height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;background:#0b1324;color:#64748b;";
            wrap.innerHTML = `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>`;
            if (labelTxt) {
                const sp = document.createElement("span");
                sp.textContent = labelTxt;
                sp.style.cssText = "font-size:8.5px;font-family:monospace;color:#64748b;line-height:1;";
                wrap.appendChild(sp);
            }
            return wrap;
        };

        const ezOpenImageLightbox = ({ src, title = "", subtitle = "" }) => {
            if (!src) return;
            const prevLb = document.getElementById("ez-mp-image-lightbox");
            if (prevLb) prevLb.remove();

            const lb = document.createElement("div");
            lb.id = "ez-mp-image-lightbox";
            lb.style.cssText = "position:fixed;inset:0;z-index:100025;background:rgba(2,6,23,0.88);backdrop-filter:blur(5px);display:flex;align-items:center;justify-content:center;padding:24px;box-sizing:border-box;";

            const box = document.createElement("div");
            box.style.cssText = "display:flex;flex-direction:column;gap:10px;max-width:92vw;max-height:90vh;background:#0b1220;border:1px solid #334155;border-radius:10px;padding:12px 14px;box-shadow:0 24px 64px rgba(0,0,0,0.75);box-sizing:border-box;";

            const topBar = document.createElement("div");
            topBar.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:12px;";
            const titleWrap = document.createElement("div");
            titleWrap.style.cssText = "display:flex;align-items:center;gap:8px;min-width:0;flex:1;";
            const titleEl = document.createElement("span");
            titleEl.textContent = title || ezTr("mp.picker_preview_title", "Image Preview");
            titleEl.style.cssText = "font-size:13px;font-weight:600;color:#f1f5f9;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;";
            const metaEl = document.createElement("span");
            metaEl.textContent = subtitle || "";
            metaEl.style.cssText = "font-size:11.5px;color:#94a3b8;font-family:monospace;font-variant-numeric:tabular-nums;white-space:nowrap;flex-shrink:0;";
            titleWrap.append(titleEl, metaEl);

            const closeBtn = document.createElement("button");
            closeBtn.type = "button";
            closeBtn.textContent = ezTr("mp.picker_close", "Close");
            closeBtn.style.cssText = "background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:6px;padding:4px 10px;font-size:11.5px;cursor:pointer;white-space:nowrap;flex-shrink:0;";
            topBar.append(titleWrap, closeBtn);

            const imgWrap = document.createElement("div");
            imgWrap.style.cssText = "display:flex;align-items:center;justify-content:center;background:#020617;border:1px solid #1e293b;border-radius:7px;overflow:hidden;min-width:260px;min-height:180px;";
            const fullImg = document.createElement("img");
            fullImg.src = src;
            fullImg.alt = title || "Preview";
            fullImg.referrerPolicy = "no-referrer";
            fullImg.style.cssText = "display:block;max-width:86vw;max-height:76vh;object-fit:contain;";
            fullImg.onload = () => {
                if (fullImg.naturalWidth > 0 && fullImg.naturalHeight > 0) {
                    const dimTxt = `${fullImg.naturalWidth}×${fullImg.naturalHeight}`;
                    metaEl.textContent = subtitle ? `${subtitle} · ${dimTxt}` : dimTxt;
                }
            };
            fullImg.onerror = () => {
                imgWrap.innerHTML = "";
                const fb = ezCreateThumbFallbackSvg(ezTr("mp.picker_img_missing", "Image unavailable"));
                fb.style.padding = "48px 64px";
                imgWrap.appendChild(fb);
            };
            imgWrap.appendChild(fullImg);
            box.append(topBar, imgWrap);
            lb.appendChild(box);

            const closeLb = () => {
                document.removeEventListener("keydown", onKey, true);
                lb.remove();
            };
            const onKey = (ev) => {
                if (ev.key === "Escape") {
                    ev.preventDefault();
                    ev.stopPropagation();
                    closeLb();
                }
            };
            const isolateEv = (ev) => { ev.stopPropagation(); };
            ["wheel", "mousewheel", "mousedown", "pointerdown", "mouseup", "keydown", "keyup"].forEach(evName => {
                lb.addEventListener(evName, isolateEv, false);
            });
            lb.addEventListener("wheel", (ev) => { ev.preventDefault(); ev.stopPropagation(); }, { passive: false });
            closeBtn.onclick = closeLb;
            lb.onclick = (ev) => { if (ev.target === lb) closeLb(); };
            document.addEventListener("keydown", onKey, true);
            document.body.appendChild(lb);
        };

        const ezOpenThumbnailImagePicker = ({ charLabel = "Character", currentName = "", onSelect }) => {
            const prevPk = document.getElementById("ez-mp-thumb-picker-modal");
            if (prevPk) prevPk.remove();

            const overlay = document.createElement("div");
            overlay.id = "ez-mp-thumb-picker-modal";
            overlay.style.cssText = "position:fixed;inset:0;z-index:100015;background:rgba(2,6,23,0.72);backdrop-filter:blur(3px);display:flex;align-items:center;justify-content:center;padding:20px;box-sizing:border-box;";

            const panel = document.createElement("div");
            panel.style.cssText = "width:min(590px,94vw);max-height:min(80vh,680px);display:flex;flex-direction:column;background:#111622;border:1px solid #334155;border-radius:10px;box-shadow:0 24px 64px rgba(0,0,0,0.78);overflow:hidden;font-family:system-ui,-apple-system,sans-serif;";

            // Header: title + search + upload + close
            const hdr = document.createElement("div");
            hdr.style.cssText = "display:flex;flex-direction:column;gap:8px;padding:12px 14px 10px 14px;background:#0b1220;border-bottom:1px solid #1e293b;";

            const hdrTop = document.createElement("div");
            hdrTop.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:10px;";
            const hdrTitle = document.createElement("div");
            hdrTitle.textContent = ezTr("mp.picker_title", "Select Reference Image") + (charLabel ? ` — ${charLabel}` : "");
            hdrTitle.style.cssText = "font-size:13px;font-weight:600;color:#e2e8f0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;";
            const closeBtn = document.createElement("button");
            closeBtn.type = "button";
            closeBtn.textContent = "✕";
            closeBtn.title = ezTr("mp.picker_close", "Close");
            closeBtn.style.cssText = "background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:6px;width:28px;height:28px;font-size:13px;cursor:pointer;display:flex;align-items:center;justify-content:center;flex-shrink:0;";
            hdrTop.append(hdrTitle, closeBtn);

            const toolsRow = document.createElement("div");
            toolsRow.style.cssText = "display:flex;align-items:center;gap:8px;";
            const filterInp = document.createElement("input");
            filterInp.type = "text";
            filterInp.placeholder = ezTr("mp.picker_filter_ph", "Filter list...");
            filterInp.style.cssText = "flex:1;min-width:0;background:#060a14;color:#f1f5f9;border:1px solid #334155;border-radius:6px;padding:7px 10px;font-size:12.5px;outline:none;box-sizing:border-box;";
            filterInp.onfocus = () => { filterInp.style.borderColor = "#38bdf8"; };
            filterInp.onblur = () => { filterInp.style.borderColor = "#334155"; };

            const fileInput = document.createElement("input");
            fileInput.type = "file";
            fileInput.accept = "image/png,image/jpeg,image/webp,image/bmp,image/gif";
            fileInput.style.display = "none";

            const uploadBtn = document.createElement("button");
            uploadBtn.type = "button";
            uploadBtn.textContent = ezTr("mp.picker_upload_btn", "+ Upload Image");
            uploadBtn.style.cssText = "background:#0ea5e9;color:#020617;border:none;border-radius:6px;padding:7px 12px;font-size:12px;font-weight:600;cursor:pointer;white-space:nowrap;flex-shrink:0;";
            toolsRow.append(filterInp, uploadBtn, fileInput);
            hdr.append(hdrTop, toolsRow);

            const listEl = document.createElement("div");
            listEl.className = "ez-mp-thumb-picker-list";
            listEl.style.cssText = "flex:1;overflow-y:auto;overscroll-behavior:contain;padding:4px 0;min-height:240px;";

            const footerEl = document.createElement("div");
            footerEl.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;padding:8px 14px;background:#0b1220;border-top:1px solid #1e293b;font-size:11px;color:#94a3b8;font-family:monospace;font-variant-numeric:tabular-nums;";
            const countEl = document.createElement("span");
            countEl.textContent = ezTr("mp.picker_loading", "Loading input images...");
            const hintEl = document.createElement("span");
            hintEl.textContent = ezTr("mp.picker_hint", "Click row to select · Click zoom to enlarge");
            footerEl.append(countEl, hintEl);

            panel.append(hdr, listEl, footerEl);
            overlay.appendChild(panel);

            let allItems = [];
            let closed = false;

            const closePicker = () => {
                closed = true;
                document.removeEventListener("keydown", onKey, true);
                overlay.remove();
            };

            const onKey = (ev) => {
                if (ev.key === "Escape") {
                    if (document.getElementById("ez-mp-image-lightbox")) return;
                    ev.preventDefault();
                    ev.stopPropagation();
                    closePicker();
                }
            };

            const stopProp = (ev) => { ev.stopPropagation(); };
            ["mousedown", "pointerdown", "mouseup", "keydown", "keyup", "contextmenu"].forEach(evName => {
                overlay.addEventListener(evName, stopProp, false);
            });
            overlay.addEventListener("wheel", (ev) => {
                ev.stopPropagation();
                if (!listEl.contains(ev.target)) {
                    ev.preventDefault();
                    return;
                }
                const dy = Number(ev.deltaY || 0);
                const atTop = listEl.scrollTop <= 0 && dy < 0;
                const atBot = (listEl.scrollTop + listEl.clientHeight >= listEl.scrollHeight - 1) && dy > 0;
                if (atTop || atBot) ev.preventDefault();
            }, { passive: false });

            const renderSkeleton = () => {
                listEl.innerHTML = "";
                for (let i = 0; i < 6; i++) {
                    const sk = document.createElement("div");
                    sk.style.cssText = "display:flex;align-items:center;gap:12px;padding:8px 14px;border-bottom:1px solid #162033;";
                    sk.innerHTML = `<div style="width:48px;height:48px;border-radius:6px;background:#1e293b;flex-shrink:0;"></div><div style="flex:1;display:flex;flex-direction:column;gap:6px;"><div style="height:12px;width:62%;border-radius:4px;background:#1e293b;"></div><div style="height:10px;width:28%;border-radius:4px;background:#172133;"></div></div>`;
                    listEl.appendChild(sk);
                }
            };

            const renderList = (queryStr = "") => {
                const q = String(queryStr || "").trim().toLowerCase();
                const filtered = q ? allItems.filter(it => String(it.name || "").toLowerCase().includes(q)) : allItems;
                listEl.innerHTML = "";
                if (filtered.length === 0) {
                    const empty = document.createElement("div");
                    empty.style.cssText = "padding:36px 20px;text-align:center;color:#94a3b8;font-size:12.5px;";
                    empty.textContent = q
                        ? ezTr("mp.picker_no_match", "No matching images found.")
                        : ezTr("mp.picker_empty", "No images found in ComfyUI input folder. Use Upload Image above.");
                    listEl.appendChild(empty);
                    countEl.textContent = `0 / ${allItems.length}`;
                    return;
                }
                const curNorm = String(currentName || "").trim().replace(/\\/g, "/");
                const frag = document.createDocumentFragment();
                filtered.forEach(item => {
                    const isSelected = curNorm && (item.name === curNorm || item.filename === curNorm);
                    const row = document.createElement("div");
                    row.style.cssText = `display:flex;align-items:center;gap:12px;padding:7px 14px;border-bottom:1px solid #162033;cursor:pointer;background:${isSelected ? "#0e223d" : "transparent"};transition:background 120ms ease;`;
                    row.onmouseenter = () => { if (!isSelected) row.style.background = "#182235"; };
                    row.onmouseleave = () => { if (!isSelected) row.style.background = "transparent"; };

                    const thumbUrl = buildViewUrl(item.filename, item.subfolder || "", "input");
                    const thumbWrap = document.createElement("div");
                    thumbWrap.style.cssText = `width:48px;height:48px;border-radius:6px;overflow:hidden;background:#060a14;border:1px solid ${isSelected ? "#38bdf8" : "#263248"};flex-shrink:0;display:flex;align-items:center;justify-content:center;`;
                    const imgEl = document.createElement("img");
                    imgEl.src = thumbUrl;
                    imgEl.alt = item.filename;
                    imgEl.loading = "lazy";
                    imgEl.decoding = "async";
                    imgEl.referrerPolicy = "no-referrer";
                    imgEl.style.cssText = "width:100%;height:100%;object-fit:cover;display:block;";
                    imgEl.onerror = () => {
                        thumbWrap.innerHTML = "";
                        thumbWrap.appendChild(ezCreateThumbFallbackSvg(""));
                    };
                    thumbWrap.appendChild(imgEl);

                    const textCol = document.createElement("div");
                    textCol.style.cssText = "flex:1;min-width:0;display:flex;flex-direction:column;gap:3px;";

                    const nameEl = document.createElement("div");
                    nameEl.textContent = item.filename || item.name;
                    nameEl.title = item.name;
                    nameEl.style.cssText = `font-size:13px;font-weight:${isSelected ? "700" : "500"};color:${isSelected ? "#7dd3fc" : "#f1f5f9"};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;`;

                    const metaEl = document.createElement("div");
                    metaEl.style.cssText = "display:flex;align-items:center;gap:6px;font-size:11px;color:#94a3b8;font-family:monospace;font-variant-numeric:tabular-nums;";
                    const dimSpan = document.createElement("span");
                    const hasDims = Number(item.width) > 0 && Number(item.height) > 0;
                    dimSpan.textContent = hasDims ? `${item.width}×${item.height}` : "…";
                    if (!hasDims) {
                        imgEl.onload = () => {
                            if (imgEl.naturalWidth > 0 && imgEl.naturalHeight > 0) {
                                item.width = imgEl.naturalWidth;
                                item.height = imgEl.naturalHeight;
                                dimSpan.textContent = `${item.width}×${item.height}`;
                            }
                        };
                    }
                    const iconSpan = document.createElement("span");
                    iconSpan.innerHTML = `<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="#38bdf8" stroke-width="2" style="vertical-align:-1px;"><rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="8.5" cy="8.5" r="1.5"/><path d="m21 15-5-5L5 21"/></svg>`;
                    metaEl.append(iconSpan, dimSpan);
                    if (item.subfolder) {
                        const subSpan = document.createElement("span");
                        subSpan.textContent = `· ${item.subfolder}`;
                        subSpan.style.cssText = "color:#64748b;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;";
                        metaEl.appendChild(subSpan);
                    }
                    textCol.append(nameEl, metaEl);

                    const zoomBtn = document.createElement("button");
                    zoomBtn.type = "button";
                    zoomBtn.title = ezTr("mp.picker_zoom_tip", "Enlarge preview");
                    zoomBtn.style.cssText = "background:#0b1220;color:#94a3b8;border:1px solid #263248;border-radius:6px;width:30px;height:30px;display:flex;align-items:center;justify-content:center;cursor:pointer;flex-shrink:0;";
                    zoomBtn.innerHTML = `<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/><line x1="11" y1="8" x2="11" y2="14"/><line x1="8" y1="11" x2="14" y2="11"/></svg>`;
                    zoomBtn.onmouseenter = () => { zoomBtn.style.color = "#38bdf8"; zoomBtn.style.borderColor = "#38bdf8"; };
                    zoomBtn.onmouseleave = () => { zoomBtn.style.color = "#94a3b8"; zoomBtn.style.borderColor = "#263248"; };
                    zoomBtn.onclick = (ev) => {
                        ev.stopPropagation();
                        ezOpenImageLightbox({
                            src: thumbUrl,
                            title: item.filename || item.name,
                            subtitle: item.subfolder || "",
                        });
                    };

                    row.onclick = () => {
                        closePicker();
                        if (typeof onSelect === "function") onSelect(item.name);
                    };

                    row.append(thumbWrap, textCol, zoomBtn);
                    frag.appendChild(row);
                });
                listEl.appendChild(frag);
                countEl.textContent = `${filtered.length} / ${allItems.length}`;
            };

            const loadItems = async () => {
                renderSkeleton();
                try {
                    const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/input_images?limit=500");
                    if (resp && resp.ok) {
                        const data = await resp.json();
                        if (data && data.status === "ok" && Array.isArray(data.images)) {
                            allItems = data.images;
                            if (!closed) renderList(filterInp.value);
                            return;
                        }
                    }
                } catch (_) { /* fallback to widget list */ }
                const fallbackNames = ezListComfyInputImagesForCharBank();
                allItems = fallbackNames.map(n => {
                    const sp = ezSplitInputRelPath(n);
                    return { name: sp.name, filename: sp.filename, subfolder: sp.subfolder, width: 0, height: 0 };
                });
                if (!closed) renderList(filterInp.value);
            };

            filterInp.addEventListener("input", () => { renderList(filterInp.value); });
            uploadBtn.onclick = () => { fileInput.click(); };
            fileInput.onchange = async () => {
                const f = fileInput.files && fileInput.files[0];
                fileInput.value = "";
                if (!f) return;
                const origTxt = uploadBtn.textContent;
                uploadBtn.disabled = true;
                uploadBtn.textContent = ezTr("mp.picker_uploading", "Uploading...");
                try {
                    const fd = new FormData();
                    fd.append("image", f);
                    fd.append("type", "input");
                    fd.append("overwrite", "false");
                    const upResp = await api.fetchApi("/upload/image", { method: "POST", body: fd });
                    if (!upResp || !upResp.ok) throw new Error(`HTTP ${upResp ? upResp.status : "error"}`);
                    const upData = await upResp.json();
                    const upFile = String((upData && upData.name) || f.name || "").trim();
                    const upSub = String((upData && upData.subfolder) || "").trim();
                    const relName = upSub ? `${upSub.replace(/\/+$/, "")}/${upFile}` : upFile;
                    closePicker();
                    if (typeof onSelect === "function" && relName) onSelect(relName);
                } catch (err) {
                    setStatus(`⚠️ Upload error: ${err.message || err}`, "#f87171");
                } finally {
                    uploadBtn.disabled = false;
                    uploadBtn.textContent = origTxt;
                }
            };

            closeBtn.onclick = closePicker;
            overlay.onclick = (ev) => { if (ev.target === overlay) closePicker(); };
            document.addEventListener("keydown", onKey, true);
            document.body.appendChild(overlay);
            setTimeout(() => { if (!closed) filterInp.focus(); }, 30);
            loadItems();
        };

        const ezFetchCharacterBank = async (st) => {
            if (!st || !st.project_id) return;
            const reqPid = String(st.project_id);
            try {
                const ed = ezIsSequencerFreemium() ? "freemium" : "pro";
                const resp = await api.fetchApi(`/ez_cinematrix/multi_prompt/character_bank?project_id=${encodeURIComponent(reqPid)}&edition=${ed}`);
                if (!resp || !resp.ok) return;
                const data = await resp.json();
                if (String(st.project_id || "") !== reqPid) return;
                if (data && data.status === "ok" && data.character_bank && typeof data.character_bank === "object") {
                    st.character_bank = data.character_bank;
                    st._charBankRev = Date.now();
                    persistState(st);
                    renderCards();
                }
            } catch (_) { /* offline/init safe */ }
        };

        const ezToggleCharacterPin = async (st, charId, nextPinned) => {
            if (!st || !st.project_id) return;
            const isFree = ezIsSequencerFreemium();
            if (isFree) {
                setStatus(ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO."), "#c084fc");
                return;
            }
            try {
                const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/character_bank/pin", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        project_id: st.project_id,
                        char_id: charId,
                        pinned: Boolean(nextPinned),
                        edition: "pro",
                    }),
                });
                const data = resp ? await resp.json() : null;
                if (data && data.pro_required) {
                    setStatus(ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO."), "#c084fc");
                    return;
                }
                if (data && data.status === "ok" && data.character_bank) {
                    st.character_bank = data.character_bank;
                    st._charBankRev = Date.now();
                    persistState(st);
                    renderCards();
                    setStatus(
                        nextPinned
                            ? ezTr("mp.cb_pinned_ok", `🔒 Locked ${charId.toUpperCase()} CharacterFrame across upcoming scenes.`).replace("{char}", charId.toUpperCase())
                            : ezTr("mp.cb_unpinned_ok", `🔓 Unlocked ${charId.toUpperCase()} — next rendered scene will auto-update CharacterFrame.`).replace("{char}", charId.toUpperCase()),
                        nextPinned ? "#fbbf24" : "#38bdf8"
                    );
                } else if (data && data.message) {
                    setStatus(`⚠️ ${data.message}`, "#f87171");
                }
            } catch (err) {
                setStatus(`⚠️ Character Bank pin error: ${err.message || err}`, "#f87171");
            }
        };

        const ezSyncChar1ImageToNode13Slot2 = (imageName) => {
            const cleanName = String(imageName || "").trim().replace(/\\/g, "/");
            if (!cleanName || cleanName.toLowerCase() === "none") return false;
            const n13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
            if (!n13 || !Array.isArray(n13.widgets)) return false;
            const wS2 = n13.widgets.find(w => w && w.name === "slot2_person_image");
            if (!wS2) return false;
            if (wS2.options && Array.isArray(wS2.options.values) && !wS2.options.values.includes(cleanName)) {
                wS2.options.values.push(cleanName);
            }
            const ok = ezSetNodeWidgetValue(n13, "slot2_person_image", cleanName);
            if (ok && typeof n13.setDirtyCanvas === "function") {
                try { n13.setDirtyCanvas(true, true); } catch (_) {}
            }
            return ok;
        };

        const ezSetCharacterBankFrame = async (st, charId, imageName, action = "set", meta = null) => {
            const liveSt = (node && node._ezMpState) ? node._ezMpState : st;
            if (!liveSt) return;
            if (!liveSt.project_id) {
                liveSt.project_id = makeDefaultState().project_id;
                persistState(liveSt);
            }
            const cid = String(charId || "char_1").trim().toLowerCase();
            const act = String(action || "set").trim().toLowerCase();
            const isFree = ezIsSequencerFreemium();
            if (isFree && !(act === "delete" || act === "clear")) {
                const proMsg = ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO.");
                liveSt._charBankNotice = { type: "error", text: proMsg, ts: Date.now() };
                setStatus(proMsg, "#c084fc");
                renderCards();
                return;
            }
            const noticeTs = Date.now();
            if (act === "set") {
                liveSt._charBankNotice = {
                    type: "loading",
                    text: _mpBi(`⏳ Updating ${cid.toUpperCase()} reference image...`, `⏳ Uppdaterar referensbild för ${cid.toUpperCase()}...`),
                    ts: noticeTs,
                };
                renderCards();
            }
            try {
                const payload = {
                    project_id: liveSt.project_id,
                    char_id: cid,
                    image_name: imageName || "",
                    action: act,
                    edition: isFree ? "freemium" : "pro",
                };
                if (meta && typeof meta === "object") {
                    if (typeof meta.display_label === "string") payload.display_label = meta.display_label;
                    if (typeof meta.appearance_note === "string") payload.appearance_note = meta.appearance_note;
                }
                const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/character_bank/set_frame", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(payload),
                });
                let data = null;
                let rawText = "";
                if (resp) {
                    try {
                        rawText = await resp.text();
                        data = rawText ? JSON.parse(rawText) : null;
                    } catch (_) {
                        data = null;
                    }
                }
                if (data && data.pro_required) {
                    const proMsg = ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO.");
                    liveSt._charBankNotice = { type: "error", text: proMsg, ts: Date.now() };
                    setStatus(proMsg, "#c084fc");
                    renderCards();
                    return;
                }
                if (resp && resp.ok && data && data.status === "ok" && data.character_bank) {
                    const prevBank = (liveSt.character_bank && typeof liveSt.character_bank === "object") ? liveSt.character_bank : {};
                    const nextBank = Object.assign({}, data.character_bank);
                    if (act !== "delete" && act !== "clear") {
                        Object.keys(prevBank).forEach(k => {
                            if (!nextBank[k] && prevBank[k] && typeof prevBank[k] === "object") {
                                nextBank[k] = prevBank[k];
                            }
                        });
                    }
                    liveSt.character_bank = nextBank;
                    liveSt._charBankRev = Date.now();
                    let syncedSlot2 = false;
                    if (act === "set" && cid === "char_1") {
                        const rawRel = String(imageName || "").trim().replace(/\\/g, "/");
                        const isRelInput = Boolean(rawRel && !rawRel.startsWith("/") && !/^[a-zA-Z]:\//.test(rawRel));
                        const entryObj = nextBank[cid] || {};
                        const slot2Val = isRelInput ? rawRel : String(entryObj.staged_input_name || "").trim();
                        if (slot2Val) {
                            syncedSlot2 = ezSyncChar1ImageToNode13Slot2(slot2Val);
                        }
                    }
                    let okMsg = "";
                    let okColor = "#4ade80";
                    if (act === "reset") {
                        okMsg = ezTr("mp.cb_unpinned_ok", `🔓 Unlocked ${cid.toUpperCase()} — next rendered scene will auto-update CharacterFrame.`).replace("{char}", cid.toUpperCase());
                        okColor = "#38bdf8";
                    } else if (act === "set") {
                        okMsg = syncedSlot2
                            ? _mpBi(
                                `🖼️ Updated & pinned ${cid.toUpperCase()} + synced to EZ [13] Slot 2.`,
                                `🖼️ Bytte & fäste bild för ${cid.toUpperCase()} + synkade till EZ [13] Slot 2.`
                            )
                            : ezTr("mp.cb_replaced_ok", `🖼️ Set & pinned custom CharacterFrame for ${cid.toUpperCase()}.`).replace("{char}", cid.toUpperCase());
                    } else if (act === "update_meta") {
                        okMsg = _mpBi(`✏️ Updated ${cid.toUpperCase()} name & appearance.`, `✏️ Uppdaterade namn & utseende för ${cid.toUpperCase()}.`);
                    }
                    const okTs = Date.now();
                    liveSt._charBankNotice = okMsg ? { type: "ok", text: okMsg, ts: okTs } : null;
                    persistState(liveSt);
                    renderCards();
                    if (okMsg) {
                        setStatus(okMsg, okColor);
                        setTimeout(() => {
                            if (liveSt._charBankNotice && liveSt._charBankNotice.ts === okTs) {
                                liveSt._charBankNotice = null;
                                renderCards();
                            }
                        }, 6000);
                    }
                } else {
                    const httpCode = resp ? Number(resp.status || 0) : 0;
                    const srvMsg = (data && data.message)
                        ? String(data.message)
                        : (rawText ? rawText.slice(0, 180) : `HTTP ${httpCode || "network error"}`);
                    const restartHint = (httpCode === 404 || httpCode >= 500)
                        ? _mpBi(" (Restart ComfyUI if you just updated EZ Cinematrix)", " (Starta om ComfyUI om du nyss uppdaterade EZ Cinematrix)")
                        : "";
                    const errMsg = `⚠️ ${srvMsg}${restartHint}`;
                    liveSt._charBankNotice = { type: "error", text: errMsg, ts: Date.now() };
                    setStatus(errMsg, "#f87171");
                    renderCards();
                }
            } catch (err) {
                const errMsg = `⚠️ Character Bank update error: ${err && err.message ? err.message : err}`;
                liveSt._charBankNotice = { type: "error", text: errMsg, ts: Date.now() };
                setStatus(errMsg, "#f87171");
                renderCards();
            }
        };

        const ezDeleteCharacterBankEntry = async (st, charId) => {
            if (!st) return;
            const cid = String(charId || "").trim().toLowerCase();
            if (!cid) return;
            const isHero1 = cid === "char_1";
            const nextBank = Object.assign({}, (st.character_bank && typeof st.character_bank === "object") ? st.character_bank : {});
            delete nextBank[cid];
            st.character_bank = nextBank;
            if (!isHero1 && Array.isArray(st.scenes)) {
                st.scenes.forEach(sc => {
                    if (!sc) return;
                    if (Array.isArray(sc.selected_characters)) {
                        const filtered = sc.selected_characters.filter(x => String(x || "").toLowerCase() !== cid);
                        sc.selected_characters = filtered.length > 0 ? filtered : ["char_1"];
                    }
                    if (String(sc.primary_character_id || "").toLowerCase() === cid) {
                        sc.primary_character_id = (Array.isArray(sc.selected_characters) && sc.selected_characters[0]) || "char_1";
                    }
                });
            }
            st._charBankRev = Date.now();
            persistState(st);
            renderCards();
            setStatus(
                isHero1
                    ? ezTr("mp.cb_cleared_ok", "🗑️ Cleared Character 1 frame — ready for a fresh image or auto-capture.")
                    : ezTr("mp.cb_deleted_ok", `🗑️ Removed ${cid.toUpperCase()} from Character Bank.`).replace("{char}", cid.toUpperCase()),
                "#94a3b8"
            );
            if (st.project_id) {
                await ezSetCharacterBankFrame(st, cid, "", isHero1 ? "clear" : "delete");
            }
        };

        const ezBuildCharacterBankRefPack = async (st, charId, opts = {}) => {
            if (!st) return "";
            const isFree = ezIsSequencerFreemium();
            const cid = String(charId || "").trim().toLowerCase();
            if (!cid) return "";
            if (isFree && cid !== "char_1") {
                if (!opts.silent) {
                    setStatus(ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO."), "#c084fc");
                }
                return "";
            }
            const bank = (st.character_bank && typeof st.character_bank === "object") ? st.character_bank : {};
            const entry = bank[cid] || {};
            const staged = String(entry.staged_input_name || "").trim();
            const isManualPin = entry.source_scene_id === "manual_pin" || /_manual_pin_.*_char_frame\.png$/i.test(staged);
            let srcImg = "";
            if (staged && (isManualPin || !ezIsAutoSequencerStagedImage(staged))) {
                srcImg = staged;
            } else if (cid === "char_1") {
                srcImg = ezResolveSlot1HeroCharacterImage();
            }
            if (!srcImg) {
                if (!opts.silent) {
                    const cLabel = String(entry.display_label || cid.toUpperCase());
                    setStatus(_mpBi(
                        `⚠️ Choose a clean reference photo for ${cLabel} first before building its RefPack.`,
                        `⚠️ Välj först en egen referensbild för ${cLabel} innan du bygger dess RefPack.`
                    ), "#fbbf24");
                }
                return "";
            }
            const node05 = ezFindSiblingNodeByBaseType(node, "EZCinematrixVideoEngineAndLoraStack");
            const vaeName = node05 && Array.isArray(node05.widgets)
                ? String((node05.widgets.find(w => w && w.name === "video_vae_name") || {}).value || "").trim()
                : "";
            const safePid = String(st.project_id || "movie").replace(/[^a-zA-Z0-9_-]+/g, "_");
            const packName = cid === "char_1" ? `${safePid}_hero_char` : `${safePid}_${cid}`;
            const dispName = String(entry.display_label || cid.toUpperCase());
            if (!opts.silent) {
                setStatus(
                    ezTr("mp.cb_pack_building", "🧬 Building {char} RefPack...").replace("{char}", dispName),
                    "#38bdf8"
                );
            }
            try {
                const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/build_hero_refpack", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        image_name: srcImg,
                        pack_name: packName,
                        vae_name: vaeName,
                        default_strength: 1.0,
                        default_copies: 2,
                        role: "character",
                        allow_manual_pin: true,
                        project_id: st.project_id || "",
                        char_id: cid,
                    }),
                });
                const data = await resp.json();
                if (resp.ok && data && data.status === "ok" && data.filename) {
                    if (Array.isArray(data.refpacks) && data.refpacks.length > 0) {
                        EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks = data.refpacks;
                        EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded = true;
                    }
                    if (data.character_bank && typeof data.character_bank === "object") {
                        st.character_bank = data.character_bank;
                    } else {
                        if (!st.character_bank || typeof st.character_bank !== "object") st.character_bank = {};
                        st.character_bank[cid] = Object.assign({}, st.character_bank[cid] || {}, { refpack_file: data.filename });
                    }
                    const node13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
                    if (node13 && Array.isArray(node13.widgets)) {
                        for (const wN of ["h3_refpack_file", "h3_refpack_b_file"]) {
                            const ww = node13.widgets.find(w => w && w.name === wN);
                            if (ww && ww.options && Array.isArray(ww.options.values) && !ww.options.values.includes(data.filename)) {
                                ww.options.values.push(data.filename);
                            }
                        }
                        if (cid === "char_1" && (!st.hero_character_refpack || st.hero_character_refpack === "Follow [13]")) {
                            st.hero_character_refpack = data.filename;
                            ezSetNodeWidgetValue(node13, "h3_refpack_file", data.filename);
                        }
                    }
                    st._charBankRev = Date.now();
                    persistState(st);
                    if (!opts.skipRender) renderCards();
                    if (!opts.silent) {
                        setStatus(
                            ezTr("mp.cb_pack_ok", "✅ {char} RefPack ready: {file}")
                                .replace("{char}", dispName)
                                .replace("{file}", data.filename),
                            "#4ade80"
                        );
                    }
                    return String(data.filename);
                }
                if (!opts.silent) {
                    setStatus(`⚠️ ${(data && data.message) || "RefPack build failed"}`, "#f87171");
                }
            } catch (err) {
                if (!opts.silent) {
                    setStatus(`⚠️ RefPack build error: ${err.message || err}`, "#f87171");
                }
            }
            return "";
        };

        const executeSingleVideoScenePass = async (st, scIdx, prevStagedInputName, scene1AnchorInput = "", heroCharInput = "", bgmRunState = null) => {
            const sc = st.scenes[scIdx];
            if (!sc) return prevStagedInputName;
            const node01 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCanvasIngest");
            const node02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
            const node06 = ezFindSiblingNodeByBaseType(node, "EZCinematrixVideoDirectorAndGuide");
            const node07 = ezFindSiblingNodeByBaseType(node, "EZCinematrixJointAVTemporalSampler");
            const node12 = ezFindSiblingNodeByBaseType(node, "EZCinematrixSunoMusicVideoStudio");
            const node13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
            const node14 = ezFindSiblingNodeByBaseType(node, "EZCinematrixPipelineSwitchboard");
            const node17 = null;
            const node08 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCinemaVault");

            // Check Switchboard [14] Omni-Reference bypass shield (NOTE: bypassing [15] RefPack Builder must NOT block [13] RefPack loading!)
            let omniBypassed14 = false;
            if (node14 && Array.isArray(node14.widgets)) {
                const wOmni13 = node14.widgets.find(w => w && w.name === "enable_omni_reference_13");
                if (wOmni13 && wOmni13.value === false) omniBypassed14 = true;
            }

            // Snapshot [02], [12], [13], [14] & [03-04] Krea-2 states to restore cleanly in finally
            const savedQueue02 = node02 && Array.isArray(node02.widgets)
                ? ((node02.widgets.find(w => w && w.name === "multi_prompt_queue_json") || {}).value || "")
                : "";
            const savedCont02 = node02 && Array.isArray(node02.widgets)
                ? ((node02.widgets.find(w => w && w.name === "scene_continuity_mode") || {}).value || "")
                : "";
            const savedAud02 = node02 && Array.isArray(node02.widgets)
                ? ((node02.widgets.find(w => w && w.name === "audio_soundtrack_mode") || {}).value || "")
                : "";
            const savedCam02 = node02 && Array.isArray(node02.widgets)
                ? ((node02.widgets.find(w => w && w.name === "camera_movement") || {}).value || "")
                : "";
            const savedSourceMode12 = node12 && Array.isArray(node12.widgets)
                ? ((node12.widgets.find(w => w && w.name === "source_mode") || {}).value || "")
                : "";
            const savedLocalAud12 = node12 && Array.isArray(node12.widgets)
                ? ((node12.widgets.find(w => w && w.name === "local_audio_file") || {}).value || "")
                : "";
            const savedCustomAud12 = node12 && Array.isArray(node12.widgets)
                ? ((node12.widgets.find(w => w && w.name === "custom_audio_path") || {}).value || "")
                : "";
            const savedOffset12 = node12 && Array.isArray(node12.widgets)
                ? ((node12.widgets.find(w => w && w.name === "start_offset_sec") || {}).value)
                : undefined;
            const savedVolDb12 = node12 && Array.isArray(node12.widgets)
                ? ((node12.widgets.find(w => w && w.name === "bgm_underlay_volume_db") || {}).value)
                : undefined;
            const spName12 = node12 && Array.isArray(node12.widgets)
                ? String((node12.widgets.find(w => w && w.name === "sound_pack_name") || {}).value || "").trim()
                : "";
            const spAudioLinked12 = Boolean(
                node12 && Array.isArray(node12.inputs)
                && node12.inputs.some(inp => inp && inp.name === "sound_pack_audio" && inp.link != null)
            );
            const node12HasActiveVoicePack = Boolean(
                (spName12 && !spName12.toLowerCase().startsWith("none")) || spAudioLinked12
            );
            const savedSuno14 = node14 && Array.isArray(node14.widgets)
                ? ((node14.widgets.find(w => w && w.name === "enable_suno_music_12") || {}).value)
                : undefined;
            const savedSlot1_13 = node13 && Array.isArray(node13.widgets)
                ? ((node13.widgets.find(w => w && w.name === "slot1_master_image") || {}).value || "")
                : "";
            const savedSlot2_13 = node13 && Array.isArray(node13.widgets)
                ? ((node13.widgets.find(w => w && w.name === "slot2_person_image") || {}).value || "")
                : "";
            const savedRpA_13 = node13 && Array.isArray(node13.widgets)
                ? ((node13.widgets.find(w => w && w.name === "h3_refpack_file") || {}).value || "None")
                : "None";
            const savedRpB_13 = node13 && Array.isArray(node13.widgets)
                ? ((node13.widgets.find(w => w && w.name === "h3_refpack_b_file") || {}).value || "None")
                : "None";
            const savedRoleMap13 = {};
            if (node13 && Array.isArray(node13.widgets)) {
                for (const rk of EZ_MP_REFPACK_ROLE_KEYS) {
                    const rw = node13.widgets.find(w => w && w.name === `h3_refpack_use_${rk}`);
                    if (rw) savedRoleMap13[rk] = Boolean(rw.value);
                }
            }
            const savedMode14 = node14 && Array.isArray(node14.widgets)
                ? ((node14.widgets.find(w => w && w.name === "pipeline_execution_mode") || {}).value || "")
                : "";
            const savedKrea14 = node14 && Array.isArray(node14.widgets)
                ? ((node14.widgets.find(w => w && w.name === "enable_krea2_image_03_04") || {}).value)
                : undefined;
            const savedBehav14 = node14 && Array.isArray(node14.widgets)
                ? ((node14.widgets.find(w => w && w.name === "bypass_behavior") || {}).value || "")
                : "";
            const savedProdMode06 = node06 && Array.isArray(node06.widgets)
                ? ((node06.widgets.find(w => w && w.name === "production_mode") || {}).value || "")
                : "";
            const savedHourglass07 = node07 && Array.isArray(node07.widgets)
                ? ((node07.widgets.find(w => w && w.name === "token_hourglass_mode") || {}).value || "")
                : "";
            const savedExecMode17 = node17 && Array.isArray(node17.widgets)
                ? ((node17.widgets.find(w => w && w.name === "execution_mode") || {}).value || "")
                : "";
            const savedDirectKreaNodes = [];
            let tempSlot1Cleared = false;
            let tempSlot2Injected = false;
            let tempDirectI2VBypassedKrea2 = false;
            let tempRefpacksMutated13 = false;
            let tempProdMode06Changed = false;
            let tempHourglass07Changed = false;
            let tempExecMode17Changed = false;
            let tempNode12Mutated = false;
            let tempSuno14Mutated = false;

            // Apply user-selected Smart Hourglass & EZ [17] Pipeline Policy (restored cleanly in finally)
            const hgPipeMode = String(st.hourglass_pipeline_mode || "auto_smart").toLowerCase();
            if (hgPipeMode !== "manual_nodes") {
                if (node07 && Array.isArray(node07.widgets)) {
                    const wHg07 = node07.widgets.find(w => w && w.name === "token_hourglass_mode");
                    const hgVals = (wHg07 && wHg07.options && Array.isArray(wHg07.options.values)) ? wHg07.options.values : [];
                    let targetHg07 = null;
                    if (hgPipeMode === "native_quality") {
                        targetHg07 = hgVals.find(v => /^off\b|native\s+tokens/i.test(String(v))) || "Off (100% Native Tokens)";
                    } else if (hgPipeMode === "fast_draft") {
                        targetHg07 = hgVals.find(v => /max\s+speed|all\s+steps/i.test(String(v))) || "Max Speed (All Steps + Sparse-Attn Ready)";
                    } else {
                        targetHg07 = hgVals.find(v => /^balanced/i.test(String(v))) || "Balanced (Full-Res Final 25% + Face Lock)";
                    }
                    if (targetHg07 && String(savedHourglass07) !== String(targetHg07)) {
                        if (ezSetNodeWidgetValue(node07, "token_hourglass_mode", targetHg07)) {
                            tempHourglass07Changed = true;
                        }
                    }
                }
                if (node17 && Array.isArray(node17.widgets) && hgPipeMode !== "fast_draft") {
                    const curExec17Low = String(savedExecMode17 || "").trim().toLowerCase();
                    if (curExec17Low.startsWith("draft_fast_latent_assembly")) {
                        const wEx17 = node17.widgets.find(w => w && w.name === "execution_mode");
                        const ex17Vals = (wEx17 && wEx17.options && Array.isArray(wEx17.options.values)) ? wEx17.options.values : [];
                        const safeOpt17 = ex17Vals.find(v => /master_finish|standard|full_res/i.test(String(v))) || ex17Vals.find(v => !/^draft_fast/i.test(String(v)));
                        if (safeOpt17 && ezSetNodeWidgetValue(node17, "execution_mode", safeOpt17)) {
                            tempExecMode17Changed = true;
                        }
                    }
                }
            }

            const n12AudioInfo = ezInspectNode12AudioMode();
            const masterBgmOverride = String((bgmRunState && bgmRunState.masterBgmPath) || "").trim();
            const effBgmFile = ezResolveSceneEffectiveBgm(st, sc, masterBgmOverride);
            const sceneFollowsNode12Live = ezSceneUsesFollowNode12Bgm(st, sc);
            const rawSceneBgmChoice = String((sc && sc.bgm_loop_file) || "Follow Global").trim();
            const resolvedSceneBgmLabel = (!rawSceneBgmChoice || /^(?:follow global|global|default)$/i.test(rawSceneBgmChoice))
                ? String((st && st.global_bgm_loop) || "Follow [12]").trim()
                : rawSceneBgmChoice;
            const sceneExplicitlyMutedBgm = /^(?:none|off|silent|mute|tyst)$/i.test(resolvedSceneBgmLabel);
            const forceLiveForLipsync = Boolean(n12AudioInfo.isVocalLipsync && sceneFollowsNode12Live);
            const bgmRoutingMode = forceLiveForLipsync
                ? "live_ez12_per_scene"
                : String(st.bgm_routing_mode || "master_stitch").toLowerCase();
            const node12NotSourceBypass = Boolean(
                node12 && Array.isArray(node12.widgets)
                && !String(savedSourceMode12 || "").trim().toLowerCase().startsWith("bypass")
            );
            const node12HasConfiguredSunoLive = Boolean(
                node12NotSourceBypass
                && (
                    Boolean(effBgmFile)
                    || n12AudioInfo.active
                    || node12HasActiveVoicePack
                    || Boolean(String((node12.widgets.find(w => w && w.name === "suno_song_url_or_id") || {}).value || "").trim())
                    || /suno[\s_-]*api|ace[-_\s]*step/i.test(String(savedSourceMode12 || ""))
                    || sceneFollowsNode12Live
                )
            );
            const liveSceneHasBgm = bgmRoutingMode === "live_ez12_per_scene"
                && (!sceneExplicitlyMutedBgm)
                && (Boolean(effBgmFile) || (sceneFollowsNode12Live && node12HasConfiguredSunoLive));
            const isVocalLipsyncScene = Boolean(liveSceneHasBgm && sceneFollowsNode12Live && n12AudioInfo.isVocalLipsync);
            const hasAnyMasterBgm = bgmRoutingMode !== "live_ez12_per_scene" && ezHasAnyActiveSequenceBgm(st, masterBgmOverride);

            const isFreeRun = ezIsSequencerFreemium();
            const sceneCastIds = ezResolveSceneCastIds(sc, st.character_bank, isFreeRun);
            const primaryCastId = sceneCastIds[0] || "char_1";
            const secondaryCastId = (!isFreeRun && sceneCastIds.length >= 2) ? sceneCastIds[1] : "";
            const isSoloSecondaryCast = Boolean(!isFreeRun && sceneCastIds.length === 1 && primaryCastId !== "char_1");
            const isDualCharCast = Boolean(!isFreeRun && sceneCastIds.length >= 2);

            // Auto-build missing MiniMax-H3 RefPacks for cast secondary characters (manual_pin photo -> .safetensors) before configuring [13]
            if (!isFreeRun && node13 && !omniBypassed14 && sc.continuity_mode !== "standalone" && sceneCastIds.length > 0) {
                for (const cidAuto of sceneCastIds) {
                    if (cidAuto === "char_1") continue;
                    const cEntAuto = st.character_bank && st.character_bank[cidAuto];
                    const hasExistingPack = Boolean(cEntAuto && String(cEntAuto.refpack_file || "").trim());
                    const stagedAuto = String((cEntAuto && cEntAuto.staged_input_name) || "").trim();
                    const canEncodeAuto = Boolean(stagedAuto && (cEntAuto.source_scene_id === "manual_pin" || /_manual_pin_.*_char_frame\.png$/i.test(stagedAuto) || !ezIsAutoSequencerStagedImage(stagedAuto)));
                    if (!hasExistingPack && canEncodeAuto) {
                        await ezBuildCharacterBankRefPack(st, cidAuto, { skipRender: true });
                    }
                }
            }

            if (node02) {
                let effScenePrompt = ezMpAutoWrapQuotedDialogueTags(sc.prompt);
                const _charNotesForScene = [];
                const _castSummaryParts = [];
                const _scCharIds02 = sceneCastIds.length > 0 ? sceneCastIds : [primaryCastId];
                _scCharIds02.forEach(cid => {
                    const cNum = cid.replace(/^char_/i, "");
                    const cEnt = st.character_bank && st.character_bank[cid];
                    const cLbl = String((cEnt && cEnt.display_label) || `Character ${cNum}`).trim();
                    const note = String((cEnt && cEnt.appearance_note) || "").trim();
                    if (isDualCharCast) {
                        _castSummaryParts.push(note ? `<Character ${cNum}> (${cLbl}: ${note})` : `<Character ${cNum}> (${cLbl})`);
                    } else if (note && !effScenePrompt.toLowerCase().includes(note.toLowerCase())) {
                        _charNotesForScene.push(`${cLbl}: ${note}`);
                    }
                });
                if (isDualCharCast && _castSummaryParts.length >= 2) {
                    effScenePrompt = `${effScenePrompt}\n[Active Cast (2-Character Scene): ${_castSummaryParts.join(" + ")}]`;
                } else if (_charNotesForScene.length > 0) {
                    effScenePrompt = `${effScenePrompt}\n[Character Appearance: ${_charNotesForScene.join(" | ")}]`;
                }
                ezSetNodeWidgetValue(node02, "user_input", effScenePrompt);
                const _scContAnalysis = ezAnalyzeSceneAudioAndContinuity(sc, scIdx);
                const _sceneCtrlHeader = JSON.stringify({
                    ez_sequencer_scene_ctx: {
                        post_stitch_bgm_expected: Boolean(hasAnyMasterBgm),
                        preserve_physical_sfx: true,
                        silence_non_dialogue_speech_band: true,
                        hero_char_refpack_all_windows: Boolean(st.lock_slot1_character_chain !== false && sc.continuity_mode !== "standalone" && !_scContAnalysis.charOff),
                        story_timeline_lock: Boolean(_scContAnalysis.storyTimelineLock),
                        continuity_shift_reason: String(_scContAnalysis.reason || "same_timeline"),
                        active_cast_ids: sceneCastIds,
                        dual_character_mode: isDualCharCast,
                    },
                });
                ezSetNodeWidgetValue(node02, "multi_prompt_queue_json", _sceneCtrlHeader);
                if (sc.duration_sec > 0) {
                    ezSetNodeWidgetValue(node02, "master_duration", "custom");
                    ezSetNodeWidgetValue(node02, "custom_duration_seconds", Number(sc.duration_sec));
                }
                const hasMultiShots = (Number(sc.shot_count || 0) >= 2) || /\[\s*shot\s*2\s*\]/i.test(String(sc.prompt || ""));
                const _scPromptStr = String(sc.prompt || "");
                const _distinctSubrooms = new Set(
                    (_scPromptStr.toLowerCase().match(/\b(?:kitchen|bedroom|bathroom|living\s+room|balcony|rooftop|garage|basement)\b/g) || [])
                        .map(s => s.replace(/\s+/g, "_"))
                );
                const hasExplicitLocationChangeCue = /\[\s*(?:scene[\s_-]*cut|hard[\s_-]*cut|smash[\s_-]*cut|match[\s_-]*cut)\s*\]|\b(?:hard\s+cut\s+to|smash\s+cut\s+to|match\s+cut\s+to|cut\s+to\s*:|meanwhile|flashback|hours\s+later|later\s+that\s+(?:night|day|evening|morning)|(?:another|different|other)\s+(?:car|vehicle|room|apartment|office|cafe)|steps?\s+(?:out\s+of|into)\s+the\s+(?:car|vehicle|building|street|alley|apartment|kitchen|bedroom|bathroom)|gets?\s+(?:into|out\s+of)\s+the\s+(?:car|vehicle)|enters?\s+the\s+(?:car|building|apartment|stairwell|alley|street|kitchen|bedroom|bathroom)|outside\s+to\s+inside|interior\s+to\s+exterior|new\s+location)\b/i.test(_scPromptStr) || (_distinctSubrooms.size >= 2);
                if (hasMultiShots && hasExplicitLocationChangeCue && String(savedCont02 || "").toLowerCase().includes("locked_stage")) {
                    const wCont02 = node02.widgets && node02.widgets.find(w => w && w.name === "scene_continuity_mode");
                    const cVals = (wCont02 && wCont02.options && Array.isArray(wCont02.options.values)) ? wCont02.options.values : [];
                    const dynOpt = cVals.find(v => /hollywood_multi_scene|auto_from_prompt/i.test(String(v)));
                    if (dynOpt) ezSetNodeWidgetValue(node02, "scene_continuity_mode", dynOpt);
                }
                const hasExplicitStaticCam = /\b(?:camera\s+(?:holds?\s+steady|remains?\s+still|stays?\s+(?:still|steady|locked|fixed))|framing\s+remains?\s+locked|static\s+(?:locked|tripod)?\s*camera|locked[-\s]?off\s+camera)\b/i.test(String(sc.prompt || ""));
                if (hasMultiShots && !hasExplicitStaticCam && String(savedCam02 || "").toLowerCase().includes("locked-off tripod")) {
                    const wCam02 = node02.widgets && node02.widgets.find(w => w && w.name === "camera_movement");
                    const camVals = (wCam02 && wCam02.options && Array.isArray(wCam02.options.values)) ? wCam02.options.values : [];
                    const dynCam = camVals.find(v => /tracking\s+shot|dolly-in/i.test(String(v))) || camVals.find(v => !/locked-off/i.test(String(v)));
                    if (dynCam) ezSetNodeWidgetValue(node02, "camera_movement", dynCam);
                }
                const hasDlg = Boolean(sc.has_dialogue) || EZ_MP_DIALOGUE_CUE_RE.test(String(sc.prompt || ""));
                const audLow02 = String(savedAud02 || "").toLowerCase();
                const wAud02 = node02.widgets && node02.widgets.find(w => w && w.name === "audio_soundtrack_mode");
                const aVals = (wAud02 && wAud02.options && Array.isArray(wAud02.options.values)) ? wAud02.options.values : [];
                // In Master Score mode (or silent scene in Live [12] mode), keep scene render clean (dialogue + SFX only) so Master Stitcher adds unbroken multi-ambient BGM with ZERO double-mixing!
                const suppressPerSceneBgmUnderlay = hasAnyMasterBgm || (bgmRoutingMode === "live_ez12_per_scene" && !liveSceneHasBgm);
                const sceneRequestsDiegeticMusic = /\b(?:sing(?:s|ing)?\s+(?:a\s+song|lyrics|on\s+stage|into\s+a\s+mic)|play(?:s|ing)?\s+(?:the\s+|a\s+)?(?:piano|guitar|violin|cello|drums?|saxophone|instrument)|live\s+band|concert\s+stage|orchestra|pianist|guitarist|violinist|singer|opera|choir|sjunger|spelar\s+(?:piano|gitarr|fiol|trummor))\b/i.test(String(sc.prompt || ""));
                const isCleanDryMode02 = (audLow02.startsWith("sfx_and_speech") && !audLow02.includes("bgm_underlay")) || audLow02.startsWith("sfx_only");
                if (isVocalLipsyncScene) {
                    const vocalOpt = aVals.find(v => /bgm_with_vocals/i.test(String(v)));
                    if (vocalOpt) ezSetNodeWidgetValue(node02, "audio_soundtrack_mode", vocalOpt);
                } else if (suppressPerSceneBgmUnderlay && (!sceneRequestsDiegeticMusic) && (audLow02.includes("bgm_underlay") || !isCleanDryMode02)) {
                    const cleanOpt = hasDlg
                        ? aVals.find(v => /sfx_and_speech/i.test(String(v)) && !/bgm_underlay/i.test(String(v)))
                        : aVals.find(v => /^sfx_only/i.test(String(v)));
                    if (cleanOpt) ezSetNodeWidgetValue(node02, "audio_soundtrack_mode", cleanOpt);
                } else if (liveSceneHasBgm && (!audLow02.includes("bgm_underlay")) && (audLow02.startsWith("sfx_only") || audLow02.startsWith("sfx_and_speech") || audLow02.startsWith("auto") || !audLow02)) {
                    const underlayOpt = aVals.find(v => /sfx_speech_and_bgm_underlay/i.test(String(v)));
                    if (underlayOpt) ezSetNodeWidgetValue(node02, "audio_soundtrack_mode", underlayOpt);
                } else if (hasDlg && audLow02.startsWith("sfx_only")) {
                    const speechOpt = aVals.find(v => /sfx_and_speech/i.test(String(v)) && !/bgm_underlay/i.test(String(v)));
                    if (speechOpt) ezSetNodeWidgetValue(node02, "audio_soundtrack_mode", speechOpt);
                } else if (!hasDlg && audLow02.startsWith("sfx_and_speech") && !audLow02.includes("bgm_underlay") && !liveSceneHasBgm) {
                    const sfxOpt = aVals.find(v => /^sfx_only/i.test(String(v)));
                    if (sfxOpt) ezSetNodeWidgetValue(node02, "audio_soundtrack_mode", sfxOpt);
                }
                const wSeed02 = node02.widgets && node02.widgets.find(w => w && w.name === "compiler_seed");
                if (wSeed02 && st.global_seed_step !== "fixed") {
                    const baseS = Number(wSeed02.value) || 42;
                    ezSetNodeWidgetValue(node02, "compiler_seed", st.global_seed_step === "random" ? Math.floor(Math.random() * 1e9) : baseS + 1);
                }
            }

            // Route EZ [12] Suno / Ambient Audio Studio according to Live [12] (default / Lip-Sync) vs Master Score Post-Stitch mode
            if (hasAnyMasterBgm) {
                if (node12 && node12HasActiveVoicePack) {
                    const wSrc12 = node12.widgets && node12.widgets.find(w => w && w.name === "source_mode");
                    const sVals12 = (wSrc12 && wSrc12.options && Array.isArray(wSrc12.options.values)) ? wSrc12.options.values : [];
                    const bypassSrcOpt12 = sVals12.find(v => /^bypass/i.test(String(v))) || "Bypass / Off (Standard Video)";
                    ezSetNodeWidgetValue(node12, "source_mode", bypassSrcOpt12);
                    tempNode12Mutated = true;
                    if (node14 && Array.isArray(node14.widgets) && savedSuno14 === false) {
                        const wMode14 = node14.widgets.find(w => w && w.name === "pipeline_execution_mode");
                        if (wMode14 && wMode14.options && Array.isArray(wMode14.options.values)) {
                            const customOpt = wMode14.options.values.find(v => /custom_manual_switches/i.test(String(v)));
                            if (customOpt) ezSetNodeWidgetValue(node14, "pipeline_execution_mode", customOpt);
                        }
                        ezSetNodeWidgetValue(node14, "enable_suno_music_12", true);
                        syncEzSwitchboardToGraph(node14);
                        tempSuno14Mutated = true;
                    }
                } else if (node14 && Array.isArray(node14.widgets) && savedSuno14 === true) {
                    const wBehav14 = node14.widgets.find(w => w && w.name === "bypass_behavior");
                    if (wBehav14 && wBehav14.options && Array.isArray(wBehav14.options.values)) {
                        const bypassOpt = wBehav14.options.values.find(v => /bypass_mode_4|bypass/i.test(String(v)) && !/mute/i.test(String(v)));
                        if (bypassOpt) ezSetNodeWidgetValue(node14, "bypass_behavior", bypassOpt);
                    }
                    const wMode14 = node14.widgets.find(w => w && w.name === "pipeline_execution_mode");
                    if (wMode14 && wMode14.options && Array.isArray(wMode14.options.values)) {
                        const customOpt = wMode14.options.values.find(v => /custom_manual_switches/i.test(String(v)));
                        if (customOpt) ezSetNodeWidgetValue(node14, "pipeline_execution_mode", customOpt);
                    }
                    ezSetNodeWidgetValue(node14, "enable_suno_music_12", false);
                    syncEzSwitchboardToGraph(node14);
                    tempSuno14Mutated = true;
                }
            } else if (bgmRoutingMode === "live_ez12_per_scene") {
                if (liveSceneHasBgm && node12) {
                    const loopKeyLive = effBgmFile || "__NODE12_LIVE_SUNO__";
                    if (!sceneFollowsNode12Live && effBgmFile) {
                        const isAbsPath = /^(?:[a-zA-Z]:[\\/]|\/)/.test(effBgmFile);
                        if (isAbsPath) {
                            ezSetNodeWidgetValue(node12, "custom_audio_path", effBgmFile);
                        } else {
                            const wLoc12 = node12.widgets && node12.widgets.find(w => w && w.name === "local_audio_file");
                            if (wLoc12 && wLoc12.options && Array.isArray(wLoc12.options.values) && !wLoc12.options.values.includes(effBgmFile)) {
                                wLoc12.options.values.push(effBgmFile);
                            }
                            ezSetNodeWidgetValue(node12, "local_audio_file", effBgmFile);
                            if (savedCustomAud12) ezSetNodeWidgetValue(node12, "custom_audio_path", "");
                        }
                    }
                    let nextOffset = 0.0;
                    if (bgmRunState) {
                        if (bgmRunState.lastLoop === loopKeyLive) {
                            nextOffset = Number(bgmRunState.offsetSec || 0.0);
                        } else {
                            bgmRunState.lastLoop = loopKeyLive;
                            bgmRunState.offsetSec = 0.0;
                            nextOffset = 0.0;
                        }
                    }
                    ezSetNodeWidgetValue(node12, "start_offset_sec", Number(nextOffset.toFixed(3)));
                    if (!isVocalLipsyncScene) {
                        const rawScDb = sc.bgm_volume_db;
                        const effLiveDb = (rawScDb !== null && rawScDb !== undefined && rawScDb !== "" && Number.isFinite(Number(rawScDb)))
                            ? Number(rawScDb)
                            : (Number.isFinite(Number(st.bgm_volume_db)) ? Number(st.bgm_volume_db) : null);
                        if (effLiveDb !== null) {
                            ezSetNodeWidgetValue(node12, "bgm_underlay_volume_db", Math.max(-48, Math.min(0, effLiveDb)));
                        }
                    }
                    tempNode12Mutated = true;
                    if (node12.mode === 4 || node12.mode === 2) {
                        node12.mode = 0;
                        if (node12._ezLastSunoMeta && node12._ezLastSunoMeta.suno_bypassed) {
                            node12._ezLastSunoMeta = null;
                        }
                        if (typeof node12.setDirtyCanvas === "function") node12.setDirtyCanvas(true, true);
                    }
                    if (node14 && Array.isArray(node14.widgets) && savedSuno14 === false) {
                        const wMode14 = node14.widgets.find(w => w && w.name === "pipeline_execution_mode");
                        if (wMode14 && wMode14.options && Array.isArray(wMode14.options.values)) {
                            const customOpt = wMode14.options.values.find(v => /custom_manual_switches/i.test(String(v)));
                            if (customOpt) ezSetNodeWidgetValue(node14, "pipeline_execution_mode", customOpt);
                        }
                        ezSetNodeWidgetValue(node14, "enable_suno_music_12", true);
                        syncEzSwitchboardToGraph(node14);
                        tempSuno14Mutated = true;
                    }
                } else {
                    if (bgmRunState) { bgmRunState.lastLoop = ""; bgmRunState.offsetSec = 0.0; }
                    if (sceneExplicitlyMutedBgm && !node12HasActiveVoicePack && node14 && Array.isArray(node14.widgets) && savedSuno14 === true) {
                        ezSetNodeWidgetValue(node14, "enable_suno_music_12", false);
                        syncEzSwitchboardToGraph(node14);
                        tempSuno14Mutated = true;
                    }
                }
            }

            // Configure [13] Dual RefPacks (Pack A Primary Character + Pack B Secondary Character / World), 6 Role Toggles, & Slot-2 Face-ID Chain Lock
            if (node13 && !omniBypassed14) {
                const rawScenePackA = String(sc.refpack_file || "Follow [13]").trim();
                const rawScenePackB = String(sc.refpack_b_file || "None").trim() || "None";
                const bankNow = (st.character_bank && typeof st.character_bank === "object") ? st.character_bank : {};
                let effPackA = "Follow [13]";
                if (rawScenePackA && rawScenePackA !== "Follow [13]") {
                    effPackA = rawScenePackA;
                } else if (isSoloSecondaryCast) {
                    const secPack = String((bankNow[primaryCastId] && bankNow[primaryCastId].refpack_file) || "").trim();
                    effPackA = secPack || "None";
                } else if (st.hero_character_refpack && st.hero_character_refpack !== "Follow [13]") {
                    effPackA = String(st.hero_character_refpack).trim();
                } else if (bankNow.char_1 && String(bankNow.char_1.refpack_file || "").trim()) {
                    effPackA = String(bankNow.char_1.refpack_file).trim();
                }

                let effPackB = rawScenePackB;
                if ((!effPackB || effPackB.toLowerCase() === "none") && isDualCharCast && secondaryCastId) {
                    const sec2Pack = String((bankNow[secondaryCastId] && bankNow[secondaryCastId].refpack_file) || "").trim();
                    if (sec2Pack) effPackB = sec2Pack;
                }

                const ensureDropdownVal = (wName, val) => {
                    const ww = node13.widgets && node13.widgets.find(w => w && w.name === wName);
                    if (ww && ww.options && Array.isArray(ww.options.values) && val && !ww.options.values.includes(val)) {
                        ww.options.values.push(val);
                    }
                    return ezSetNodeWidgetValue(node13, wName, val);
                };

                if (sc.continuity_mode === "standalone" || effPackA.toLowerCase() === "none") {
                    ensureDropdownVal("h3_refpack_file", "None");
                    tempRefpacksMutated13 = true;
                } else if (effPackA && effPackA !== "Follow [13]") {
                    ensureDropdownVal("h3_refpack_file", effPackA);
                    tempRefpacksMutated13 = true;
                }
                if (sc.continuity_mode === "standalone" || effPackB.toLowerCase() === "none") {
                    ensureDropdownVal("h3_refpack_b_file", "None");
                    tempRefpacksMutated13 = true;
                } else if (effPackB && effPackB !== "Follow [13]") {
                    ensureDropdownVal("h3_refpack_b_file", effPackB);
                    tempRefpacksMutated13 = true;
                }

                // Apply 6 granular per-scene RefPack role switches (Char / Outfit / Loc / Item / Style / Voice)
                const scRoles = ezMpNormalizeRefpackRoles(sc.refpack_roles);
                for (const rk of EZ_MP_REFPACK_ROLE_KEYS) {
                    if (ezSetNodeWidgetValue(node13, `h3_refpack_use_${rk}`, Boolean(scRoles[rk]))) {
                        tempRefpacksMutated13 = true;
                    }
                }

                // Release [13] Slot #1 Master Image composition lock on Scene 2+ Hard Cut / Seamless handoffs
                // AND preserve active cast identity in [13] Slot #2 (Face-ID)
                const hasUserSlot1 = savedSlot1_13 && String(savedSlot1_13).trim().toLowerCase() !== "none";
                const isSeamlessLastFrame = (sc.continuity_mode === "seamless_i2v_direct" || sc.continuity_mode === "seamless_frame_and_refpack") && Boolean(prevStagedInputName);
                const mustClearSlot1 =
                    sc.continuity_mode === "hard_cut_refpack_only"
                    || sc.continuity_mode === "standalone"
                    || isSeamlessLastFrame
                    || isSoloSecondaryCast;
                if (hasUserSlot1 && mustClearSlot1) {
                    if (ezSetNodeWidgetValue(node13, "slot1_master_image", "None")) {
                        tempSlot1Cleared = true;
                    }
                }
                const activeCharId = isFreeRun ? "char_1" : primaryCastId;
                const bankEntry = (bankNow && activeCharId && bankNow[activeCharId]) ? bankNow[activeCharId] : null;
                const stagedCharFrame = (bankEntry && bankEntry.staged_input_name) ? String(bankEntry.staged_input_name).trim() : "";
                const isPinnedCharFrame = Boolean(bankEntry && bankEntry.pinned && stagedCharFrame && !isFreeRun);
                const cleanSavedSlot2 = (savedSlot2_13 && String(savedSlot2_13).trim().toLowerCase() !== "none" && !ezIsAutoSequencerStagedImage(savedSlot2_13))
                    ? String(savedSlot2_13).trim()
                    : "";
                const cleanHeroInput = (heroCharInput && String(heroCharInput).trim().toLowerCase() !== "none" && !ezIsAutoSequencerStagedImage(heroCharInput))
                    ? String(heroCharInput).trim()
                    : "";
                const hasCleanUserHeroRef = Boolean(cleanSavedSlot2 || cleanHeroInput);
                const isSecondaryProChar = Boolean(!isFreeRun && activeCharId && activeCharId !== "char_1");
                let effectiveHeroFaceAnchor = "";
                if (isPinnedCharFrame) {
                    effectiveHeroFaceAnchor = stagedCharFrame;
                } else if (isSecondaryProChar) {
                    effectiveHeroFaceAnchor = stagedCharFrame || "";
                } else if (hasCleanUserHeroRef) {
                    effectiveHeroFaceAnchor = cleanSavedSlot2 || cleanHeroInput;
                } else {
                    effectiveHeroFaceAnchor = (scIdx > 0 && stagedCharFrame) ? stagedCharFrame : (scene1AnchorInput || "");
                }
                const usingCharacterFrameAnchor = Boolean(stagedCharFrame && effectiveHeroFaceAnchor === stagedCharFrame);
                const slot1AlreadyHoldsAnchor = hasUserSlot1 && !tempSlot1Cleared && String(savedSlot1_13).trim() === String(effectiveHeroFaceAnchor).trim();
                const slot2AlreadyMatchesHero = Boolean(
                    savedSlot2_13
                    && String(savedSlot2_13).trim().toLowerCase() !== "none"
                    && String(savedSlot2_13).trim() === String(effectiveHeroFaceAnchor).trim()
                );
                const scCharRoleEnabled = !(sc.refpack_roles && sc.refpack_roles.character === false);
                const needsKreaFaceChainLock =
                    scCharRoleEnabled
                    && st.lock_slot1_character_chain !== false
                    && !slot2AlreadyMatchesHero
                    && !slot1AlreadyHoldsAnchor
                    && Boolean(effectiveHeroFaceAnchor)
                    && (
                        isPinnedCharFrame
                        || usingCharacterFrameAnchor
                        || sc.continuity_mode === "start"
                        || sc.continuity_mode === "hard_cut_refpack_only"
                        || sc.continuity_mode === "seamless_frame_and_refpack"
                        || (sc.continuity_mode === "seamless_i2v_direct" && scIdx > 0)
                    );
                if ((!scCharRoleEnabled || (isSoloSecondaryCast && !effectiveHeroFaceAnchor)) && savedSlot2_13 && String(savedSlot2_13).trim().toLowerCase() !== "none") {
                    if (ezSetNodeWidgetValue(node13, "slot2_person_image", "None")) {
                        tempSlot2Injected = true;
                    }
                }
                if (needsKreaFaceChainLock) {
                    const wS2 = node13.widgets && node13.widgets.find(w => w && w.name === "slot2_person_image");
                    if (wS2 && wS2.options && Array.isArray(wS2.options.values) && !wS2.options.values.includes(effectiveHeroFaceAnchor)) {
                        wS2.options.values.push(effectiveHeroFaceAnchor);
                    }
                    if (ezSetNodeWidgetValue(node13, "slot2_person_image", effectiveHeroFaceAnchor)) {
                        tempSlot2Injected = true;
                        sc._activeCharFrameUsed = usingCharacterFrameAnchor ? activeCharId : "";
                    }
                }
            }

            // Configure [01] & [14] for Direct I2V (0-Jump Slot 1 or Last Frame), Krea-2 I2I, or Hard Cut T2I (with Hero Character Lock)
            const hasSavedSlot1_01 = savedSlot1_13 && String(savedSlot1_13).trim().toLowerCase() !== "none";
            const directI2VSourceName = prevStagedInputName || (scIdx === 0 ? (heroCharInput || (hasSavedSlot1_01 ? String(savedSlot1_13).trim() : "")) : "");
            const isDirectI2VActive = sc.continuity_mode === "seamless_i2v_direct" && Boolean(directI2VSourceName);
            const isKrea2I2IActive = sc.continuity_mode === "seamless_frame_and_refpack" && Boolean(prevStagedInputName);
            if (node01) {
                if (isDirectI2VActive || isKrea2I2IActive) {
                    const stagedInput01 = isDirectI2VActive ? directI2VSourceName : prevStagedInputName;
                    const wMode01 = node01.widgets && node01.widgets.find(w => w && w.name === "generation_mode");
                    const opts01 = (wMode01 && wMode01.options && Array.isArray(wMode01.options.values)) ? wMode01.options.values : [];
                    const i2iOpt = opts01.find(v => /I2I|I2V/i.test(String(v))) || "I2I / I2V (From Source Image)";
                    ezSetNodeWidgetValue(node01, "generation_mode", i2iOpt);
                    const wSrc01 = node01.widgets && node01.widgets.find(w => w && w.name === "source_image");
                    if (wSrc01 && wSrc01.options && Array.isArray(wSrc01.options.values) && !wSrc01.options.values.includes(stagedInput01)) {
                        wSrc01.options.values.push(stagedInput01);
                    }
                    ezSetNodeWidgetValue(node01, "source_image", stagedInput01);
                } else if (sc.continuity_mode === "hard_cut_refpack_only" || sc.continuity_mode === "standalone") {
                    const wMode01 = node01.widgets && node01.widgets.find(w => w && w.name === "generation_mode");
                    const opts01 = (wMode01 && wMode01.options && Array.isArray(wMode01.options.values)) ? wMode01.options.values : [];
                    const t2iOpt = opts01.find(v => /^T2I/i.test(String(v))) || "T2I (Empty Canvas)";
                    ezSetNodeWidgetValue(node01, "generation_mode", t2iOpt);
                    ezSetNodeWidgetValue(node01, "source_image", "None");
                }
            }

            // Lock EZ [06] to I2VA (pixel-locked Frame 0) during Direct I2V / Seamless Last-Frame handoffs so REF2VA never ghost-dissolves the seam!
            if (node06 && (isDirectI2VActive || isKrea2I2IActive) && /^(?:REF2VA|AUTO)$/i.test(String(savedProdMode06 || "").trim())) {
                if (ezSetNodeWidgetValue(node06, "production_mode", "I2VA")) {
                    tempProdMode06Changed = true;
                }
            }

            // Direct I2V 0-Jump: Temporarily bypass [03-04] Krea-2 in ComfyUI Native Bypass Mode (mode=4) so [01] last_frame passes straight to [06] Frame 0!
            if (isDirectI2VActive) {
                if (node14 && Array.isArray(node14.widgets)) {
                    const wBehav14 = node14.widgets.find(w => w && w.name === "bypass_behavior");
                    if (wBehav14 && wBehav14.options && Array.isArray(wBehav14.options.values)) {
                        const bypassOpt = wBehav14.options.values.find(v => /bypass_mode_4|bypass/i.test(String(v)) && !/mute/i.test(String(v)));
                        if (bypassOpt) ezSetNodeWidgetValue(node14, "bypass_behavior", bypassOpt);
                    }
                    const wMode14 = node14.widgets.find(w => w && w.name === "pipeline_execution_mode");
                    if (wMode14 && wMode14.options && Array.isArray(wMode14.options.values)) {
                        const customOpt = wMode14.options.values.find(v => /custom_manual_switches/i.test(String(v)));
                        if (customOpt) ezSetNodeWidgetValue(node14, "pipeline_execution_mode", customOpt);
                    }
                    ezSetNodeWidgetValue(node14, "enable_krea2_image_03_04", false);
                    syncEzSwitchboardToGraph(node14);
                    tempDirectI2VBypassedKrea2 = true;
                } else if (app && app.graph && Array.isArray(app.graph._nodes)) {
                    const kreaCls = EZ_SWITCHBOARD_GROUPS.enable_krea2_image_03_04 || [];
                    for (const gn of app.graph._nodes) {
                        if (gn && kreaCls.includes(stripEzEditionSuffix(gn.type))) {
                            savedDirectKreaNodes.push({ n: gn, mode: gn.mode });
                            gn.mode = 4;
                        }
                    }
                    if (savedDirectKreaNodes.length > 0) {
                        tempDirectI2VBypassedKrea2 = true;
                        app.graph.setDirtyCanvas(true, true);
                    }
                }
            }

            sc.status = "running";
            renderCards();
            const directHint = tempDirectI2VBypassedKrea2 ? " · 🔗 Direct I2V (0-Jump · Last Frame)" : "";
            const faceHint = tempSlot2Injected
                ? (sc._activeCharFrameUsed ? ` + 🧬 CharacterFrame [${sc._activeCharFrameUsed.toUpperCase()}]` : " + 🔒 Slot-1 Face-ID Lock")
                : "";
            const freeFrameHint = tempSlot1Cleared && !tempDirectI2VBypassedKrea2 ? " · Free Framing" : "";
            const liveOffTxt = bgmRunState ? `${Number(bgmRunState.offsetSec || 0).toFixed(1)}s` : "0.0s";
            const bgmHint = isVocalLipsyncScene
                ? ` · 🎤 LIP-SYNC LIVE [12] @ ${liveOffTxt}`
                : (hasAnyMasterBgm
                    ? (node12HasActiveVoicePack
                        ? _mpBi(" · 🎵 Master BGM (Stitch) · 🎙️ Voice Pack active", " · 🎵 Master BGM (Stitch) · 🎙️ Voice Pack aktivt")
                        : _mpBi(" · 🎵 Master BGM (seamless in Stitch)", " · 🎵 Master BGM (läggs sömlöst i Stitch)"))
                    : (liveSceneHasBgm ? ` · 🎧 Live [12] @ ${liveOffTxt}` : ""));
            setStatus(`⏳ Rendering ${sc.id.toUpperCase()} (${scIdx + 1}/${st.scenes.length} · ${sc.duration_sec || 10}s${directHint}${faceHint}${freeFrameHint}${bgmHint}) — fresh Qwen3-VL + H3 context...`, "#fbbf24");

            const waitP = ezWaitForSingleComfyQueueCompletion(node08 ? node08.id : null);
            try {
                await app.queuePrompt(0, 1);
                const result = await waitP;
                const vOut = (result && result.vault) || {};
                const sunoOut = (result && result.suno) || null;
                if (node12 && sunoOut && !sunoOut.suno_bypassed) {
                    const outP = String(sunoOut.audio_path || sunoOut.source_audio_path || sunoOut.master_wav_path || sunoOut.filename || "").trim();
                    if (outP && !/^none/i.test(outP)) {
                        node12._ezCachedSunoAudioPath = outP;
                        if (!st.bgm_audio_path) st.bgm_audio_path = outP;
                    }
                }
                const isFreePost = ezIsSequencerFreemium();
                const scPostChars = ezMpExtractCharactersFromPrompt(sc.prompt, isFreePost);
                const ckResp = await api.fetchApi("/ez_cinematrix/multi_prompt/record_checkpoint", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        project_id: st.project_id,
                        scene_id: sc.id,
                        scene_index: scIdx + 1,
                        prompt: sc.prompt,
                        video_path: vOut.video_path || "",
                        last_frame_path: vOut.last_frame_path || "",
                        refpack_file: sc.refpack_file || "Follow [13]",
                        continuity_mode: sc.continuity_mode || "seamless_i2v_direct",
                        duration_sec: sc.duration_sec || 10,
                        active_characters: scPostChars.active_characters,
                        edition: isFreePost ? "freemium" : "pro",
                    }),
                });
                let stagedNext = vOut.staged_input_name || "";
                let actualDurSec = Number(sc.duration_sec || 10.0);
                if (vOut.character_bank && typeof vOut.character_bank === "object") {
                    st.character_bank = Object.assign({}, st.character_bank || {}, vOut.character_bank);
                    st._charBankRev = Date.now();
                }
                if (ckResp && ckResp.ok) {
                    const ckData = await ckResp.json();
                    if (ckData && ckData.scene) {
                        sc.video_path = ckData.scene.video_path || sc.video_path;
                        sc.last_frame_path = ckData.scene.last_frame_path || sc.last_frame_path;
                        stagedNext = ckData.scene.staged_input_name || stagedNext;
                        sc.staged_input_name = stagedNext;
                        if (Array.isArray(ckData.scene.active_characters)) {
                            sc.active_characters = ckData.scene.active_characters;
                            sc.primary_character_id = ckData.scene.primary_character_id || ckData.scene.active_characters[0] || "";
                        }
                        if (Number(ckData.scene.actual_duration_sec) > 0.1) {
                            actualDurSec = Number(ckData.scene.actual_duration_sec);
                            sc.actual_duration_sec = actualDurSec;
                        }
                    }
                    if (ckData && ckData.character_bank && typeof ckData.character_bank === "object") {
                        st.character_bank = ckData.character_bank;
                        st._charBankRev = Date.now();
                    }
                }
                sc.status = "done";
                if (bgmRoutingMode === "live_ez12_per_scene" && bgmRunState && liveSceneHasBgm) {
                    bgmRunState.offsetSec = Number(bgmRunState.offsetSec || 0.0) + actualDurSec;
                }
                persistState(st);
                renderCards();
                return stagedNext;
            } finally {
                if (tempDirectI2VBypassedKrea2 || tempSuno14Mutated) {
                    if (node14 && Array.isArray(node14.widgets)) {
                        if (savedBehav14) ezSetNodeWidgetValue(node14, "bypass_behavior", savedBehav14);
                        if (savedMode14) ezSetNodeWidgetValue(node14, "pipeline_execution_mode", savedMode14);
                        if (tempDirectI2VBypassedKrea2 && typeof savedKrea14 === "boolean") ezSetNodeWidgetValue(node14, "enable_krea2_image_03_04", savedKrea14);
                        if (tempSuno14Mutated && typeof savedSuno14 === "boolean") ezSetNodeWidgetValue(node14, "enable_suno_music_12", savedSuno14);
                        syncEzSwitchboardToGraph(node14);
                    }
                    for (const item of savedDirectKreaNodes) {
                        if (item && item.n) item.n.mode = item.mode;
                    }
                    if (savedDirectKreaNodes.length > 0 && app && app.graph) app.graph.setDirtyCanvas(true, true);
                }
                if (node12 && tempNode12Mutated) {
                    if (savedSourceMode12) ezSetNodeWidgetValue(node12, "source_mode", savedSourceMode12);
                    if (savedLocalAud12) ezSetNodeWidgetValue(node12, "local_audio_file", savedLocalAud12);
                    ezSetNodeWidgetValue(node12, "custom_audio_path", savedCustomAud12 || "");
                    if (typeof savedOffset12 === "number") ezSetNodeWidgetValue(node12, "start_offset_sec", savedOffset12);
                    if (typeof savedVolDb12 === "number") ezSetNodeWidgetValue(node12, "bgm_underlay_volume_db", savedVolDb12);
                }
                if (node02) {
                    const wQ = node02.widgets && node02.widgets.find(w => w && w.name === "multi_prompt_queue_json");
                    if (wQ) wQ.value = savedQueue02 || "";
                    if (savedCont02) ezSetNodeWidgetValue(node02, "scene_continuity_mode", savedCont02);
                    if (savedAud02) ezSetNodeWidgetValue(node02, "audio_soundtrack_mode", savedAud02);
                    if (savedCam02) ezSetNodeWidgetValue(node02, "camera_movement", savedCam02);
                }
                if (node06 && tempProdMode06Changed && savedProdMode06) {
                    ezSetNodeWidgetValue(node06, "production_mode", savedProdMode06);
                }
                if (node07 && tempHourglass07Changed && savedHourglass07) {
                    ezSetNodeWidgetValue(node07, "token_hourglass_mode", savedHourglass07);
                }
                if (node17 && tempExecMode17Changed && savedExecMode17) {
                    ezSetNodeWidgetValue(node17, "execution_mode", savedExecMode17);
                }
                if (node13 && tempSlot1Cleared) {
                    ezSetNodeWidgetValue(node13, "slot1_master_image", savedSlot1_13 || "None");
                }
                if (node13 && tempSlot2Injected) {
                    ezSetNodeWidgetValue(node13, "slot2_person_image", savedSlot2_13 || "None");
                }
                if (node13 && tempRefpacksMutated13) {
                    ezSetNodeWidgetValue(node13, "h3_refpack_file", savedRpA_13 || "None");
                    ezSetNodeWidgetValue(node13, "h3_refpack_b_file", savedRpB_13 || "None");
                    for (const rk of EZ_MP_REFPACK_ROLE_KEYS) {
                        if (Object.prototype.hasOwnProperty.call(savedRoleMap13, rk)) {
                            ezSetNodeWidgetValue(node13, `h3_refpack_use_${rk}`, Boolean(savedRoleMap13[rk]));
                        }
                    }
                }
            }
        };

        const runMasterStitch = async (st, preResolvedMasterBgm = "") => {
            setStatus("🎬 Stitching scenes into Master MP4 via FFmpeg...", "#38bdf8");
            try {
                const renderedScenes = (st.scenes || []).filter(s => s && s.enabled !== false && s.video_path);
                const clipPaths = renderedScenes.map(s => s.video_path);
                const n12AudioStitch = ezInspectNode12AudioMode();
                const isLive12Mode = Boolean(
                    n12AudioStitch.isVocalLipsync
                    || String(st.bgm_routing_mode || "master_stitch").toLowerCase() === "live_ez12_per_scene"
                );
                const masterBgmOverride = isLive12Mode
                    ? ""
                    : (String(preResolvedMasterBgm || "").trim() || (await ezPreResolveNode12BgmForMasterStitch(st)) || "");
                const n12VolDb = ezResolveNode12BgmVolumeDb();
                const rawStVol = Number(st.bgm_volume_db);
                const defaultVolDb = Number.isFinite(rawStVol)
                    ? ((rawStVol === -24.0 && n12VolDb !== null) ? n12VolDb : rawStVol)
                    : (n12VolDb !== null ? n12VolDb : -14.0);
                const xfadeSec = Number.isFinite(Number(st.bgm_scene_crossfade_sec)) ? Number(st.bgm_scene_crossfade_sec) : 1.2;
                const bgmSegments = isLive12Mode
                    ? []
                    : renderedScenes.map(s => ({
                        file: ezResolveSceneEffectiveBgm(st, s, masterBgmOverride),
                        volume_db: (s.bgm_volume_db !== null && s.bgm_volume_db !== undefined && s.bgm_volume_db !== "" && Number.isFinite(Number(s.bgm_volume_db)))
                            ? Number(s.bgm_volume_db)
                            : defaultVolDb,
                    }));
                const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/stitch", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        project_id: st.project_id,
                        scene_video_paths: clipPaths.length > 0 ? clipPaths : null,
                        transition_mode: st.stitch_transition || "micro_audio_xfade",
                        crossfade_ms: 25,
                        bgm_audio_path: isLive12Mode ? "" : (masterBgmOverride || st.bgm_audio_path || ""),
                        bgm_segments: bgmSegments,
                        bgm_volume_db: defaultVolDb,
                        bgm_scene_crossfade_sec: xfadeSec,
                    }),
                });
                const data = await resp.json();
                if (resp.ok && data.status === "ok") {
                    st.master_video_info = data;
                    persistState(st);
                    showMasterVideo(data);
                    const bgmModeStr = String(data.bgm_mode || "");
                    const bgmLoopCount = Array.isArray(data.bgm_unique_loops) ? data.bgm_unique_loops.length : (Number(data.bgm_unique_loops) || 1);
                    if (!isLive12Mode && data.bgm_requested && bgmModeStr === "none") {
                        setStatus(_mpBi(
                            `⚠️ Master MP4 stitched WITHOUT background music (${data.filename}): ${data.bgm_warning || "no Suno/BGM file could be loaded from [12]"}`,
                            `⚠️ Master MP4 stitched UTAN bakgrundsmusik (${data.filename}): ${data.bgm_warning || "ingen Suno/BGM-fil kunde laddas från [12]"}`
                        ), "#fbbf24");
                    } else {
                        const bgmNote = (bgmModeStr === "multi_ambient" || bgmModeStr === "multi_ambient_score" || bgmModeStr === "single_bgm")
                            ? ` · 🎵 ${bgmLoopCount} ambient loop(s) (${defaultVolDb}dB · auto-ducked)`
                            : (n12AudioStitch.isVocalLipsync
                                ? _mpBi(" · 🎤 Live [12] Lip-Sync (unbroken original audio)", " · 🎤 Live [12] Lip-Sync (obrutet originalljud)")
                                : (isLive12Mode ? _mpBi(" · 🎧 Live [12] during generation (clean concat)", " · 🎧 Live [12] genom genereringen (clean concat)") : ""));
                        setStatus(`✅ Master MP4 stitched: ${data.filename} (${data.clip_count} scenes, ${data.total_duration_sec}s${bgmNote})`, "#4ade80");
                    }
                } else {
                    setStatus(`⚠️ Stitch failed: ${(data && data.message) || "No completed clips yet"}`, "#f87171");
                }
            } catch (e) {
                setStatus(`⚠️ Stitch error: ${e.message || e}`, "#f87171");
            }
        };

        const buildSceneCardElement = (st, sc, idx, opts = {}) => {
            const isModal = Boolean(opts && opts.isModal);
            const rpChoices = opts.rpChoices || (EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks || ["Follow [13]", "None"]);
            const rpBChoices = opts.rpBChoices || ["None", ...rpChoices.filter(x => x && x !== "Follow [13]" && x !== "None")];
            const sceneBgmChoices = opts.sceneBgmChoices || ["Follow Global", ...(EZ_MULTI_PROMPT_RUNNER_STATE.cachedAudioLoops || ["Follow [12]", "None"]).filter(x => x && x !== "Follow Global")];
            const methodMetaMap = opts.methodMetaMap;
            const rolePillLabels = opts.rolePillLabels;

            sc.index = idx + 1;
            if (!sc.id) sc.id = `scene_${String(idx + 1).padStart(2, "0")}`;
            if (!sc.refpack_b_file) sc.refpack_b_file = "None";
            sc.refpack_roles = ezMpNormalizeRefpackRoles(sc.refpack_roles);
            if (!sc.bgm_loop_file) sc.bgm_loop_file = "Follow Global";

            const card = document.createElement("div");
            card.className = isModal ? "ez-mp-modal-scene-card" : "ez-mp-scene-card";
            card.dataset.sceneIdx = String(idx);
            const stColor = sc.status === "done" ? "#22c55e" : (sc.status === "running" ? "#f59e0b" : (sc.status === "error" ? "#ef4444" : "#334155"));
            card.style.cssText = `background:${isModal ? "#0c1324" : "#0f172a"};border:1px solid ${stColor};border-radius:${isModal ? "8px" : "6px"};padding:${isModal ? "13px 15px" : "7px 8px"};display:flex;flex-direction:column;gap:${isModal ? "9px" : "5px"};opacity:${sc.enabled === false ? "0.52" : "1"};box-sizing:border-box;width:100%;`;

            const topRow = document.createElement("div");
            topRow.style.cssText = `display:flex;align-items:center;gap:${isModal ? "8px" : "5px"};flex-wrap:wrap;`;
            const chk = document.createElement("input");
            chk.type = "checkbox";
            chk.checked = sc.enabled !== false;
            if (isModal) chk.style.cssText = "width:16px;height:16px;cursor:pointer;";
            chk.onchange = () => { sc.enabled = chk.checked; persistState(st); renderCards(); };

            const numTag = document.createElement("span");
            numTag.textContent = `S${String(idx + 1).padStart(2, "0")}`;
            numTag.style.cssText = `background:#1e293b;color:#38bdf8;border:1px solid #38bdf8;border-radius:4px;padding:${isModal ? "3px 9px" : "1px 5px"};font-size:${isModal ? "13px" : "9.5px"};font-weight:bold;`;

            const contSel = document.createElement("select");
            contSel.style.cssText = `background:#06080f;color:#cbd5e1;border:1px solid #334155;border-radius:4px;padding:${isModal ? "5px 9px" : "2px 5px"};font-size:${isModal ? "12.5px" : "9px"};max-width:${isModal ? "320px" : "185px"};`;
            const activeImgInfo = ezGetActiveImageModelInfo();
            const activeImgLbl = activeImgInfo.label || "Image [03–04]";
            const contOpts = [
                ["start", ezTr("mp.cont_start", "🎬 Start")],
                ["seamless_i2v_direct", ezTr("mp.cont_direct_i2v", "🔗 Direct I2V (0-Jump · Bypass {model})").replace(/\{model\}/g, activeImgLbl)],
                ["seamless_frame_and_refpack", ezTr("mp.cont_seamless", "🎨 {model} I2I + RefPack").replace(/\{model\}/g, activeImgLbl)],
                ["hard_cut_refpack_only", ezTr("mp.cont_hardcut", "✂️ Hard Cut · Character Lock")],
                ["standalone", ezTr("mp.cont_standalone", "🧩 Standalone")],
            ];
            contOpts.forEach(([val, lbl]) => {
                const o = document.createElement("option");
                o.value = val; o.textContent = lbl;
                if (val === sc.continuity_mode) o.selected = true;
                contSel.appendChild(o);
            });
            contSel.onchange = () => {
                sc.continuity_mode = contSel.value;
                if (idx === 0) st.s1_direct_i2v_manual_override = true;
                persistState(st);
                renderCards();
            };

            const durWrap = document.createElement("label");
            durWrap.style.cssText = `display:inline-flex;align-items:center;gap:4px;font-size:${isModal ? "12.5px" : "8.5px"};color:#fbbf24;font-weight:bold;`;
            const durInp = document.createElement("input");
            durInp.type = "number";
            durInp.min = "2"; durInp.max = "180"; durInp.step = "1";
            durInp.value = String(sc.duration_sec || 10);
            durInp.title = _mpBi("Duration (s) — changing duration auto-syncs shots when Auto-Shots is enabled", "Duration (s) — ändrar du tiden synkas shots automatiskt om Auto-Shots är aktivt");
            durInp.style.cssText = `width:${isModal ? "62px" : "44px"};background:#06080f;color:#fbbf24;border:1px solid #334155;border-radius:4px;padding:${isModal ? "4px 6px" : "2px 3px"};font-size:${isModal ? "12.5px" : "9px"};text-align:center;`;
            durInp.onchange = () => {
                sc.duration_sec = Math.max(2, Math.min(180, parseFloat(durInp.value) || 10));
                if (st.auto_shot_sync !== false) {
                    const hz = ezMpReadActiveNode06Horizon(node);
                    const stepS = ezMpResolveShotWindowStepSec(hz);
                    const res = ezMpSyncSceneShotsToDuration(sc, hz);
                    if (res.action === "paused") {
                        setStatus(_mpBi(
                            `⏸️ S${String(idx + 1).padStart(2, "0")}: ${res.delta} shot(s) paused (${sc.duration_sec}s ➔ ${res.targetBudget}×${stepS}s) — no text deleted.`,
                            `⏸️ S${String(idx + 1).padStart(2, "0")}: ${res.delta} shot(s) pausade (${sc.duration_sec}s ➔ ${res.targetBudget}×${stepS}s) — ingen text raderad.`
                        ), "#fbbf24");
                    } else if (res.action === "restored") {
                        setStatus(_mpBi(
                            `♻️ S${String(idx + 1).padStart(2, "0")}: Restored ${res.delta} paused shot(s) (${sc.duration_sec}s ➔ ${res.activeCount}/${res.targetBudget}).`,
                            `♻️ S${String(idx + 1).padStart(2, "0")}: Återaktiverade ${res.delta} pausad(e) shot(s) (${sc.duration_sec}s ➔ ${res.activeCount}/${res.targetBudget}).`
                        ), "#4ade80");
                    }
                }
                persistState(st);
                renderCards();
            };
            const durUnit = document.createElement("span");
            durUnit.textContent = "s";
            durWrap.append(durInp, durUnit);

            const ctrlWrap = document.createElement("div");
            ctrlWrap.style.cssText = `margin-left:auto;display:flex;gap:${isModal ? "5px" : "3px"};align-items:center;`;
            const mkMiniBtn = (txt, title, bg, fn) => {
                const b = document.createElement("button");
                b.type = "button"; b.textContent = txt; b.title = title;
                b.style.cssText = `background:${bg};color:#e2e8f0;border:1px solid #334155;border-radius:4px;padding:${isModal ? "4px 10px" : "2px 5px"};font-size:${isModal ? "12px" : "8.5px"};cursor:pointer;`;
                b.onclick = fn;
                return b;
            };
            ctrlWrap.appendChild(mkMiniBtn("↑", "Move Up", "#1e293b", () => {
                if (idx > 0) { const t = st.scenes[idx - 1]; st.scenes[idx - 1] = sc; st.scenes[idx] = t; persistState(st); renderCards(); }
            }));
            ctrlWrap.appendChild(mkMiniBtn("↓", "Move Down", "#1e293b", () => {
                if (idx < st.scenes.length - 1) { const t = st.scenes[idx + 1]; st.scenes[idx + 1] = sc; st.scenes[idx] = t; persistState(st); renderCards(); }
            }));
            ctrlWrap.appendChild(mkMiniBtn("⧉", "Duplicate", "#1e293b", () => {
                const cp = Object.assign({}, sc, {
                    id: `scene_${String(st.scenes.length + 1).padStart(2, "0")}`,
                    refpack_roles: Object.assign({}, sc.refpack_roles),
                    status: "pending",
                    video_path: "",
                    last_frame_path: "",
                    staged_input_name: "",
                });
                st.scenes.splice(idx + 1, 0, cp); persistState(st); renderCards();
            }));
            ctrlWrap.appendChild(mkMiniBtn(ezTr("mp.rerun_scene", "🔄"), "Re-run this scene", "#1e3a8a", async () => {
                if (EZ_MULTI_PROMPT_RUNNER_STATE.running) return;
                EZ_MULTI_PROMPT_RUNNER_STATE.running = true;
                syncRunButtonsUi(true);
                const snap01 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCanvasIngest");
                const snap02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                    ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
                const orig01M = snap01 && Array.isArray(snap01.widgets) ? ((snap01.widgets.find(w => w && w.name === "generation_mode") || {}).value || "") : "";
                const orig01S = snap01 && Array.isArray(snap01.widgets) ? ((snap01.widgets.find(w => w && w.name === "source_image") || {}).value || "") : "";
                const orig02P = snap02 && Array.isArray(snap02.widgets) ? ((snap02.widgets.find(w => w && w.name === "user_input") || {}).value || "") : "";
                try {
                    const prevStage = idx > 0 ? (st.scenes[idx - 1].staged_input_name || "") : "";
                    const s1Anchor = st.scenes[0] ? (st.scenes[0].staged_input_name || "") : "";
                    const heroChar = ezResolveSlot1HeroCharacterImage();
                    const n12InfoRerun = ezInspectNode12AudioMode();
                    const isMasterMode = (!n12InfoRerun.isVocalLipsync)
                        && (String(st.bgm_routing_mode || "master_stitch").toLowerCase() !== "live_ez12_per_scene");
                    const preBgm = isMasterMode ? await ezPreResolveNode12BgmForMasterStitch(st) : "";
                    let priorOffset = 0.0;
                    if (!isMasterMode) {
                        const curLoop = ezResolveSceneEffectiveBgm(st, sc) || "__NODE12_LIVE_SUNO__";
                        for (let pIdx = 0; pIdx < idx; pIdx++) {
                            const ps = st.scenes[pIdx];
                            if (!ps || ps.enabled === false) continue;
                            const pLoop = ezResolveSceneEffectiveBgm(st, ps) || "__NODE12_LIVE_SUNO__";
                            priorOffset = (pLoop === curLoop) ? (priorOffset + Number(ps.actual_duration_sec || ps.duration_sec || 10)) : 0.0;
                        }
                    }
                    const singleBgmRunState = {
                        lastLoop: !isMasterMode ? (ezResolveSceneEffectiveBgm(st, sc) || "__NODE12_LIVE_SUNO__") : "",
                        offsetSec: priorOffset,
                        masterBgmPath: preBgm,
                    };
                    await executeSingleVideoScenePass(st, idx, prevStage, s1Anchor, heroChar, singleBgmRunState);
                    setStatus(`✅ Re-ran ${sc.id.toUpperCase()}! Click Stitch Master MP4 to update film.`, "#4ade80");
                } catch (err) {
                    sc.status = "error"; renderCards();
                    setStatus(`⚠️ Re-run error: ${err.message || err}`, "#f87171");
                } finally {
                    if (snap01 && orig01M) ezSetNodeWidgetValue(snap01, "generation_mode", orig01M);
                    if (snap01 && orig01S) ezSetNodeWidgetValue(snap01, "source_image", orig01S);
                    if (snap02 && orig02P) ezSetNodeWidgetValue(snap02, "user_input", orig02P);
                    EZ_MULTI_PROMPT_RUNNER_STATE.running = false;
                    syncRunButtonsUi(false);
                }
            }));
            ctrlWrap.appendChild(mkMiniBtn("✕", "Delete", "#450a0a", () => {
                st.scenes.splice(idx, 1); persistState(st); renderCards();
            }));

            topRow.append(chk, numTag, contSel, durWrap, ctrlWrap);

            // Compact 1-Line Collapsible Summary Toggle for RefPacks, Roles, Continuity Link & Audio
            const mInfo = methodMetaMap[sc.continuity_mode] || methodMetaMap.standalone;
            const isMetaOpen = Boolean(sc.meta_expanded);
            const metaToggleBar = document.createElement("button");
            metaToggleBar.type = "button";
            metaToggleBar.className = "ez-mp-meta-toggle";
            const pillSz = isModal ? "11px" : "8px";
            const pillPad = isModal ? "2px 7px" : "0px 4px";
            metaToggleBar.style.cssText = `display:flex;align-items:center;gap:${isModal ? "7px" : "5px"};flex-wrap:wrap;width:100%;text-align:left;background:#080e1d;border:1px solid ${isMetaOpen ? "#38bdf8" : "#1e293b"};border-radius:5px;padding:${isModal ? "6px 10px" : "3px 6px"};cursor:pointer;font-family:monospace;box-sizing:border-box;`;

            const arrowSp = document.createElement("span");
            arrowSp.textContent = isMetaOpen
                ? _mpBi("▾ ⚙ RefPack · Roles · Audio", "▾ ⚙ RefPack · Roller · Ljud")
                : _mpBi("▸ ⚙ RefPack · Roles · Audio", "▸ ⚙ RefPack · Roller · Ljud");
            arrowSp.style.cssText = `font-size:${isModal ? "11.5px" : "8.5px"};color:${isMetaOpen ? "#7dd3fc" : "#94a3b8"};font-weight:bold;white-space:nowrap;`;
            metaToggleBar.appendChild(arrowSp);

            const mPill = document.createElement("span");
            mPill.textContent = mInfo.label;
            mPill.style.cssText = `background:${mInfo.bg};color:${mInfo.fg};border:1px solid ${mInfo.bd};border-radius:3px;padding:${isModal ? "2px 7px" : "1px 5px"};font-size:${isModal ? "11px" : "7.5px"};font-weight:bold;`;
            metaToggleBar.appendChild(mPill);

            // Interactive 1-Click Scene Cast Selector chips (syncs with Character Bank & <Character N> tags)
            const isFreeCard = ezIsSequencerFreemium();
            const scTagInfoCard = ezMpExtractCharactersFromPrompt(sc.prompt, isFreeCard);
            const resolvedCastCard = ezResolveSceneCastIds(sc, st.character_bank, isFreeCard);
            const bankObjCard = (st.character_bank && typeof st.character_bank === "object") ? st.character_bank : {};
            const allCastPool = Array.from(new Set(["char_1", ...Object.keys(bankObjCard), ...resolvedCastCard]))
                .filter(c => /^char_\d+$/.test(String(c || "").toLowerCase()))
                .sort((a, b) => (parseInt(a.replace(/^char_/, ""), 10) || 1) - (parseInt(b.replace(/^char_/, ""), 10) || 1));
            const cardRev = st._charBankRev || 1;
            const castColorPal = (cidC) => {
                const n = parseInt(String(cidC || "").replace(/^char_/i, ""), 10) || 1;
                if (n === 1) return { fg: "#67e8f9", bg: "#082f49", bd: "#0891b2" };
                if (n === 2) return { fg: "#ddd6fe", bg: "#2e1065", bd: "#8b5cf6" };
                return { fg: "#fde68a", bg: "#451a03", bd: "#d97706" };
            };
            allCastPool.forEach(cidChip => {
                const cNum = cidChip.replace(/^char_/i, "");
                const bEnt = bankObjCard[cidChip];
                const isCastActive = resolvedCastCard.includes(cidChip);
                const isPinC = Boolean(bEnt && bEnt.pinned && !isFreeCard);
                const hasImgC = Boolean(bEnt && (bEnt.frame_path || bEnt.staged_input_name));
                const dispLbl = String((bEnt && bEnt.display_label) || `Character ${cNum}`).trim();
                const pal = castColorPal(cidChip);

                const cChip = document.createElement("span");
                cChip.className = "ez-mp-cast-chip";
                cChip.dataset.charId = cidChip;
                cChip.dataset.active = isCastActive ? "1" : "0";
                cChip.style.cssText = isCastActive
                    ? `display:inline-flex;align-items:center;gap:4px;font-size:${pillSz};color:${isPinC ? "#fde68a" : pal.fg};background:${isPinC ? "#451a03" : pal.bg};border:1px solid ${isPinC ? "#f59e0b" : pal.bd};border-radius:3px;padding:${pillPad};font-weight:bold;cursor:pointer;user-select:none;`
                    : `display:inline-flex;align-items:center;gap:4px;font-size:${pillSz};color:#64748b;background:#0b1120;border:1px dashed #334155;border-radius:3px;padding:${pillPad};font-weight:500;cursor:pointer;opacity:0.78;user-select:none;`;
                if (hasImgC && st.project_id) {
                    const miniAv = document.createElement("img");
                    miniAv.src = `/ez_cinematrix/multi_prompt/character_bank/preview?project_id=${encodeURIComponent(st.project_id)}&char_id=${encodeURIComponent(cidChip)}&rev=${cardRev}`;
                    miniAv.alt = dispLbl;
                    miniAv.style.cssText = `width:${isModal ? "14px" : "11px"};height:${isModal ? "14px" : "11px"};border-radius:50%;object-fit:cover;border:1px solid ${isCastActive ? pal.bd : "#334155"};flex-shrink:0;`;
                    miniAv.onerror = () => { miniAv.style.display = "none"; };
                    cChip.appendChild(miniAv);
                }
                const cTxt = document.createElement("span");
                const prefixIcon = isCastActive ? (isPinC ? "🔒 " : "✓ ") : "+ ";
                cTxt.textContent = `${prefixIcon}${dispLbl}`;
                cChip.appendChild(cTxt);
                cChip.title = ezTr("mp.cast_toggle_tip", "Click to cast/uncast this character in this scene (no prompt tag needed)");
                cChip.onclick = (ev) => {
                    ev.stopPropagation();
                    if (isFreeCard && cidChip !== "char_1") {
                        setStatus(ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO."), "#c084fc");
                        return;
                    }
                    const nextSel = isCastActive
                        ? resolvedCastCard.filter(x => x !== cidChip)
                        : [...resolvedCastCard, cidChip];
                    nextSel.sort((a, b) => (parseInt(a.replace(/^char_/, ""), 10) || 1) - (parseInt(b.replace(/^char_/, ""), 10) || 1));
                    sc.selected_characters = nextSel;
                    sc.active_characters = nextSel;
                    sc.primary_character_id = nextSel[0] || "";
                    persistState(st);
                    renderCards();
                };
                metaToggleBar.appendChild(cChip);
            });
            if (!isFreeCard && resolvedCastCard.length >= 2) {
                const dualChip = document.createElement("span");
                dualChip.className = "ez-mp-dual-char-chip";
                dualChip.textContent = ezTr("mp.card_dual_char", "👥 2-Char (Pack A + B)");
                dualChip.style.cssText = `font-size:${pillSz};color:#e9d5ff;background:#2e1065;border:1px solid #a855f7;border-radius:3px;padding:${pillPad};font-weight:bold;white-space:nowrap;`;
                metaToggleBar.appendChild(dualChip);
            }
            if (scTagInfoCard.freemium_capped) {
                const freeCapChip = document.createElement("span");
                freeCapChip.textContent = ezTr("mp.cb_freemium_cap_chip", "⭐ PRO: <Character 2+>");
                freeCapChip.title = ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO.");
                freeCapChip.style.cssText = `font-size:${pillSz};color:#e9d5ff;background:#2e1065;border:1px solid #9333ea;border-radius:3px;padding:${pillPad};`;
                metaToggleBar.appendChild(freeCapChip);
            }

            if (sc.refpack_file && sc.refpack_file !== "Follow [13]") {
                const paPill = document.createElement("span");
                paPill.textContent = `A: ${sc.refpack_file}`;
                paPill.style.cssText = `font-size:${pillSz};color:#93c5fd;background:#0f172a;border:1px solid #1d4ed8;border-radius:3px;padding:${pillPad};`;
                metaToggleBar.appendChild(paPill);
            }
            if (sc.refpack_b_file && sc.refpack_b_file !== "None") {
                const pbPill = document.createElement("span");
                pbPill.textContent = `B: ${sc.refpack_b_file}`;
                pbPill.style.cssText = `font-size:${pillSz};color:#c4b5fd;background:#1e1038;border:1px solid #6d28d9;border-radius:3px;padding:${pillPad};`;
                metaToggleBar.appendChild(pbPill);
            }
            const offRoles = rolePillLabels.filter(([rk]) => sc.refpack_roles[rk] === false);
            if (offRoles.length > 0) {
                const offPill = document.createElement("span");
                offPill.textContent = offRoles.map(([, lbl]) => `✕ ${lbl}`).join(" ");
                offPill.style.cssText = `font-size:${pillSz};color:#fca5a5;background:#2a0a0a;border:1px solid #991b1b;border-radius:3px;padding:${pillPad};`;
                metaToggleBar.appendChild(offPill);
            }
            const scAnalysis = ezAnalyzeSceneAudioAndContinuity(sc, idx);
            if (sc.continuity_mode !== "standalone") {
                const charLockPill = document.createElement("span");
                const globalChainOn = st.lock_slot1_character_chain !== false;
                if (scAnalysis.charOff || !globalChainOn) {
                    charLockPill.textContent = ezTr("mp.card_char_free", "🔓 Free Appearance (Unlocked)");
                    charLockPill.style.cssText = `font-size:${pillSz};color:#bae6fd;background:#082f49;border:1px solid #0284c7;border-radius:3px;padding:${pillPad};white-space:nowrap;cursor:pointer;`;
                } else if (scAnalysis.shiftDetected) {
                    const shiftLbl = scAnalysis.isFlashback
                        ? ezTr("mp.card_shift_flashback", "🎞️ Flashback / Memory (Free Outfit/Hair)")
                        : (scAnalysis.outfitOff
                            ? ezTr("mp.card_outfit_free", "👗 Free Outfit (Face Locked)")
                            : ezTr("mp.card_shift_change", "👗 Prompted Change (Face Locked)"));
                    charLockPill.textContent = shiftLbl;
                    charLockPill.style.cssText = `font-size:${pillSz};color:#fde68a;background:#291b05;border:1px solid #d97706;border-radius:3px;padding:${pillPad};white-space:nowrap;cursor:pointer;`;
                } else {
                    charLockPill.textContent = ezTr("mp.card_char_locked_5s", "🧬 Full Hero + Outfit (RefPack all 5s)");
                    charLockPill.style.cssText = `font-size:${pillSz};color:#a7f3d0;background:#052e1c;border:1px solid #059669;border-radius:3px;padding:${pillPad};white-space:nowrap;cursor:pointer;`;
                }
                charLockPill.title = _mpBi(
                    "Click to open Roles drawer & toggle Character / Outfit / Style lock for this scene",
                    "Klicka för att öppna Roller & slå av/på Character / Outfit / Style-lås för denna scen"
                );
                metaToggleBar.appendChild(charLockPill);
            }
            if ((scAnalysis.vocalWins + scAnalysis.silentWins) > 0) {
                const winAudPill = document.createElement("span");
                winAudPill.textContent = scAnalysis.silentWins > 0
                    ? `🎙️ ${scAnalysis.vocalWins} · 🔇 ${scAnalysis.silentWins} SFX`
                    : `🎙️ ${scAnalysis.vocalWins} · 🔊 SFX`;
                winAudPill.title = ezTr(
                    "mp.card_audio_win_tip",
                    "Dialogue vs non-dialogue 5s windows: speech band is muted on silent beats while real physical SFX (doors, footsteps) are preserved."
                );
                winAudPill.style.cssText = `font-size:${pillSz};color:#bae6fd;background:#082f49;border:1px solid #0284c7;border-radius:3px;padding:${pillPad};`;
                metaToggleBar.appendChild(winAudPill);
            }
            if ((sc.bgm_loop_file && sc.bgm_loop_file !== "Follow Global") || (sc.bgm_volume_db !== null && sc.bgm_volume_db !== undefined && sc.bgm_volume_db !== "")) {
                const audPill = document.createElement("span");
                const dbStr = (sc.bgm_volume_db !== null && sc.bgm_volume_db !== undefined && sc.bgm_volume_db !== "") ? ` ${sc.bgm_volume_db}dB` : "";
                audPill.textContent = `🎵 ${sc.bgm_loop_file || "Follow Global"}${dbStr}`;
                audPill.style.cssText = `font-size:${pillSz};color:#5eead4;background:#042f2e;border:1px solid #0d9488;border-radius:3px;padding:${pillPad};`;
                metaToggleBar.appendChild(audPill);
            }
            metaToggleBar.onclick = () => {
                sc.meta_expanded = !Boolean(sc.meta_expanded);
                persistState(st);
                renderCards();
            };

            // Collapsible Drawer (RefPacks A/B, 6 Role Pills, Link Row, Per-Scene Audio)
            const metaDrawer = document.createElement("div");
            metaDrawer.className = "ez-mp-meta-drawer";
            metaDrawer.style.cssText = `display:${isMetaOpen ? "flex" : "none"};flex-direction:column;gap:${isModal ? "7px" : "5px"};background:#070c17;border:1px solid #1e293b;border-radius:5px;padding:${isModal ? "9px 10px" : "6px"};`;

            const linkRow = document.createElement("div");
            linkRow.className = "ez-mp-link-row";
            linkRow.style.cssText = `display:flex;align-items:center;gap:${isModal ? "8px" : "6px"};flex-wrap:wrap;background:#080d1a;border:1px solid #1e293b;border-radius:4px;padding:${isModal ? "5px 8px" : "3px 5px"};`;

            const mBadge = document.createElement("span");
            mBadge.className = "ez-mp-method-badge";
            mBadge.textContent = mInfo.label;
            mBadge.style.cssText = `background:${mInfo.bg};color:${mInfo.fg};border:1px solid ${mInfo.bd};border-radius:3px;padding:${isModal ? "2px 7px" : "1px 5px"};font-size:${isModal ? "11px" : "8px"};font-weight:bold;`;
            linkRow.appendChild(mBadge);

            const linkTxtSz = isModal ? "11.5px" : "8px";
            const prevSc = idx > 0 ? st.scenes[idx - 1] : null;
            if (idx > 0 && (sc.continuity_mode === "seamless_i2v_direct" || sc.continuity_mode === "seamless_frame_and_refpack")) {
                const prevStaged = prevSc ? String(prevSc.staged_input_name || "").trim() : "";
                const prevTag = `S${String(idx).padStart(2, "0")}`;
                const curTag = `S${String(idx + 1).padStart(2, "0")}`;
                if (prevStaged) {
                    const slashIdx = prevStaged.lastIndexOf("/");
                    const thumbSub = slashIdx >= 0 ? prevStaged.slice(0, slashIdx) : "";
                    const thumbFile = slashIdx >= 0 ? prevStaged.slice(slashIdx + 1) : prevStaged;
                    const imgEl = document.createElement("img");
                    imgEl.className = "ez-mp-lastframe-thumb";
                    const lfUrl = buildViewUrl(thumbFile, thumbSub, "input");
                    imgEl.src = lfUrl;
                    imgEl.alt = `${prevTag} last frame`;
                    imgEl.title = ezTr("mp.picker_zoom_tip", "Click to enlarge preview");
                    imgEl.style.cssText = `width:${isModal ? "52px" : "42px"};height:${isModal ? "32px" : "26px"};object-fit:cover;border-radius:3px;border:1px solid #10b981;background:#020617;cursor:zoom-in;`;
                    imgEl.onclick = (ev) => {
                        ev.stopPropagation();
                        ezOpenImageLightbox({ src: lfUrl, title: `${prevTag} Last Frame`, subtitle: thumbFile });
                    };
                    linkRow.appendChild(imgEl);
                    const lfLbl = document.createElement("span");
                    lfLbl.style.cssText = `font-size:${linkTxtSz};color:#6ee7b7;`;
                    lfLbl.textContent = _mpBi(
                        `From ${prevTag} last frame ➔ ${curTag} Frame 0 (${thumbFile})`,
                        `Från ${prevTag} sista ruta ➔ ${curTag} Frame 0 (${thumbFile})`
                    );
                    linkRow.appendChild(lfLbl);
                } else {
                    const waitLbl = document.createElement("span");
                    waitLbl.style.cssText = `font-size:${linkTxtSz};color:#94a3b8;`;
                    waitLbl.textContent = _mpBi(
                        `⏳ Waiting for ${prevTag} last frame ➔ auto-fed as ${curTag} Frame 0`,
                        `⏳ Väntar på ${prevTag} sista ruta ➔ matas automatiskt in som ${curTag} Frame 0`
                    );
                    linkRow.appendChild(waitLbl);
                }
            } else if (idx === 0 && sc.continuity_mode === "seamless_i2v_direct") {
                const s1DirectLbl = document.createElement("span");
                s1DirectLbl.style.cssText = `font-size:${linkTxtSz};color:#6ee7b7;`;
                s1DirectLbl.textContent = _mpBi(
                    `🔗 Slot-1 start image ➔ S01 Frame 0 directly (${activeImgLbl} [03–04] bypassed — 0% redraw)`,
                    `🔗 Slot-1 startbild ➔ S01 Frame 0 direkt (${activeImgLbl} [03–04] bypassas — 0% omritning)`
                );
                if (activeImgInfo.filename) s1DirectLbl.title = activeImgInfo.filename;
                linkRow.appendChild(s1DirectLbl);
            } else if (idx === 0 && sc.continuity_mode === "start") {
                const s1StartLbl = document.createElement("span");
                s1StartLbl.style.cssText = `font-size:${linkTxtSz};color:#7dd3fc;`;
                s1StartLbl.textContent = st.lock_slot1_character_chain !== false
                    ? _mpBi(`🎬 ${activeImgLbl} [04] creates S01 + 🔒 Slot-1 Face-ID lock (choose '🔗 Direct I2V' for 0% redraw)`, `🎬 ${activeImgLbl} [04] skapar S01 + 🔒 Slot-1 Face-ID-lås (välj '🔗 Direkt I2V' för 0% omritning)`)
                    : _mpBi(`🎬 ${activeImgLbl} [04] creates S01 (choose '🔗 Direct I2V' to animate Slot 1 directly)`, `🎬 ${activeImgLbl} [04] skapar S01 (välj '🔗 Direkt I2V' för att animera Slot 1 direkt)`);
                if (activeImgInfo.filename) s1StartLbl.title = activeImgInfo.filename;
                linkRow.appendChild(s1StartLbl);
            } else if (idx > 0 && sc.continuity_mode === "hard_cut_refpack_only") {
                const hcLbl = document.createElement("span");
                hcLbl.style.cssText = `font-size:${linkTxtSz};color:#fcd34d;`;
                hcLbl.textContent = st.lock_slot1_character_chain !== false
                    ? _mpBi("🔒 Slot-1 character ➔ [13] Slot 2 Face-ID + Pack A/B (new location without room lock)", "🔒 Slot-1 karaktär ➔ [13] Slot 2 Face-ID + Pack A/B (ny miljö utan rumslås)")
                    : _mpBi("✂️ New location via Pack A/B RefPack", "✂️ Ny miljö via Pack A/B RefPack");
                linkRow.appendChild(hcLbl);
            }

            const rpRow = document.createElement("div");
            rpRow.style.cssText = `display:grid;grid-template-columns:1fr 1fr;gap:${isModal ? "8px" : "4px"};`;
            const mkRpCell = (lblTxt, curVal, choices, onChg, accent) => {
                const box = document.createElement("label");
                box.style.cssText = `display:flex;align-items:center;gap:5px;font-size:${isModal ? "12px" : "8.5px"};color:${accent};background:#06080f;border:1px solid #1e293b;border-radius:4px;padding:${isModal ? "5px 8px" : "2px 5px"};`;
                const sp = document.createElement("span");
                sp.textContent = lblTxt;
                sp.style.cssText = "font-weight:bold;white-space:nowrap;";
                const sel = document.createElement("select");
                sel.style.cssText = `flex:1;min-width:0;background:transparent;color:#e2e8f0;border:none;font-size:${isModal ? "12px" : "9px"};outline:none;`;
                const list = choices.includes(curVal) ? choices : [...choices, curVal].filter(Boolean);
                list.forEach(rp => {
                    const o = document.createElement("option");
                    o.value = rp; o.textContent = rp;
                    o.style.background = "#06080f";
                    if (rp === curVal) o.selected = true;
                    sel.appendChild(o);
                });
                sel.onchange = () => onChg(sel.value);
                box.append(sp, sel);
                return box;
            };
            rpRow.append(
                mkRpCell("Pack A:", sc.refpack_file || "Follow [13]", rpChoices, (v) => { sc.refpack_file = v; persistState(st); renderCards(); }, "#93c5fd"),
                mkRpCell("Pack B:", sc.refpack_b_file || "None", rpBChoices, (v) => {
                    sc.refpack_b_file = v;
                    const hasB = v && v.toLowerCase() !== "none";
                    if (hasB) sc.refpack_roles.location = true;
                    persistState(st);
                    renderCards();
                }, "#c4b5fd")
            );

            const rolesRow = document.createElement("div");
            rolesRow.className = "ez-mp-roles-row";
            rolesRow.style.cssText = `display:flex;align-items:center;gap:${isModal ? "6px" : "3px"};flex-wrap:wrap;`;
            const rTag = document.createElement("span");
            rTag.textContent = _mpBi("Roles:", "Roller:");
            rTag.style.cssText = `font-size:${isModal ? "11.5px" : "8.5px"};color:#94a3b8;`;
            rolesRow.appendChild(rTag);
            rolePillLabels.forEach(([rk, rLbl]) => {
                const isOn = sc.refpack_roles[rk] !== false;
                const rb = document.createElement("button");
                rb.type = "button";
                rb.className = `ez-mp-role-btn ez-mp-role-${rk}`;
                rb.textContent = isOn ? `✓ ${rLbl}` : `✕ ${rLbl}`;
                rb.title = `Toggle EZ [13] h3_refpack_use_${rk} for ${sc.id.toUpperCase()}`;
                rb.style.cssText = isOn
                    ? `background:#052e16;color:#86efac;border:1px solid #16a34a;border-radius:4px;padding:${isModal ? "3px 9px" : "1px 5px"};font-size:${isModal ? "11.5px" : "8px"};cursor:pointer;`
                    : `background:#2a0a0a;color:#fca5a5;border:1px solid #991b1b;border-radius:4px;padding:${isModal ? "3px 9px" : "1px 5px"};font-size:${isModal ? "11.5px" : "8px"};text-decoration:line-through;cursor:pointer;`;
                rb.onclick = () => {
                    sc.refpack_roles[rk] = !isOn;
                    if (rk === "outfit") sc.outfit_auto_disabled = !sc.refpack_roles.outfit;
                    persistState(st);
                    renderCards();
                };
                rolesRow.appendChild(rb);
            });
            if (sc.refpack_roles.outfit === false) {
                const noOutHint = document.createElement("span");
                noOutHint.style.cssText = `font-size:${isModal ? "11px" : "8px"};color:#fda4af;margin-left:4px;`;
                noOutHint.textContent = _mpBi("(Outfit OFF: unclothed/wardrobe change)", "(Outfit AV: avklädd/klädbyte)");
                rolesRow.appendChild(noOutHint);
            }

            const bgmRow = document.createElement("div");
            bgmRow.className = "ez-mp-bgm-row";
            bgmRow.style.cssText = `display:flex;align-items:center;gap:${isModal ? "8px" : "4px"};background:#061312;border:1px solid #134e4a;border-radius:4px;padding:${isModal ? "5px 9px" : "3px 6px"};`;
            const bgmLbl = document.createElement("span");
            bgmLbl.textContent = "🎵 Audio / Loop:";
            bgmLbl.style.cssText = `font-size:${isModal ? "12px" : "8.5px"};color:#5eead4;font-weight:bold;white-space:nowrap;`;
            const bgmSel = document.createElement("select");
            bgmSel.className = "ez-mp-scene-bgm-sel";
            bgmSel.style.cssText = `flex:1;min-width:0;background:transparent;color:#ccfbf1;border:none;font-size:${isModal ? "12px" : "9px"};outline:none;`;
            const scAudioList = sceneBgmChoices.includes(sc.bgm_loop_file) ? sceneBgmChoices : [...sceneBgmChoices, sc.bgm_loop_file].filter(Boolean);
            scAudioList.forEach(af => {
                const o = document.createElement("option");
                o.value = af; o.textContent = af;
                o.style.background = "#04100f";
                if (af === sc.bgm_loop_file) o.selected = true;
                bgmSel.appendChild(o);
            });
            bgmSel.onchange = () => { sc.bgm_loop_file = bgmSel.value || "Follow Global"; persistState(st); renderCards(); };
            const bgmDbSceneInp = document.createElement("input");
            bgmDbSceneInp.type = "number";
            bgmDbSceneInp.min = "-48"; bgmDbSceneInp.max = "0"; bgmDbSceneInp.step = "1";
            bgmDbSceneInp.placeholder = "dB";
            bgmDbSceneInp.title = "Optional per-scene BGM volume override (dB, e.g. -20). Empty = Global default.";
            bgmDbSceneInp.value = (sc.bgm_volume_db !== null && sc.bgm_volume_db !== undefined && sc.bgm_volume_db !== "") ? String(sc.bgm_volume_db) : "";
            bgmDbSceneInp.style.cssText = `width:${isModal ? "54px" : "42px"};background:#04100f;color:#99f6e4;border:1px solid #0f766e;border-radius:4px;padding:${isModal ? "4px 5px" : "2px 3px"};font-size:${isModal ? "12px" : "8.5px"};text-align:center;`;
            bgmDbSceneInp.onchange = () => {
                const rawV = String(bgmDbSceneInp.value || "").trim();
                sc.bgm_volume_db = rawV === "" ? null : Math.max(-48, Math.min(0, parseFloat(rawV) || -14));
                persistState(st);
                renderCards();
            };
            bgmRow.append(bgmLbl, bgmSel, bgmDbSceneInp);

            metaDrawer.append(linkRow, rpRow, rolesRow, bgmRow);

            const activeHorizon = ezMpReadActiveNode06Horizon(node);
            const stepSec = ezMpResolveShotWindowStepSec(activeHorizon);
            const targetBudget = ezMpComputeShotBudget(sc.duration_sec || 10, activeHorizon);
            const splitCur = ezMpSplitPromptPreambleAndShots(sc.prompt || "");
            const liveShotCount = splitCur.shots.length;
            sc.shot_count = liveShotCount;
            sc.target_shot_budget = targetBudget;
            const pausedList = Array.isArray(sc.paused_shots) ? sc.paused_shots.filter(Boolean) : [];
            const effectiveShotBase = liveShotCount > 0 ? liveShotCount : (String(sc.prompt || "").trim() ? 1 : 0);
            const missingShots = (pausedList.length === 0 && effectiveShotBase > 0 && targetBudget > effectiveShotBase)
                ? (targetBudget - effectiveShotBase)
                : 0;

            const metaTags = [];
            if (liveShotCount > 0) metaTags.push(`${liveShotCount}/${targetBudget} SHOTS (${stepSec}s)`);
            else if (String(sc.prompt || "").trim()) metaTags.push(_mpBi(`TARGET ${targetBudget} SHOT${targetBudget > 1 ? "S" : ""} (${stepSec}s)`, `MÅL ${targetBudget} SHOT${targetBudget > 1 ? "S" : ""} (${stepSec}s)`));
            if (pausedList.length > 0) metaTags.push(_mpBi(`⏸️ ${pausedList.length} PAUSED`, `⏸️ ${pausedList.length} PAUSADE`));
            if (sc.boilerplate_deduped) metaTags.push("✨ DEDUP");
            if (sc.has_dialogue) metaTags.push("🎙️ DIALOGUE");
            if (sc.location_summary) metaTags.push(`📍 ${sc.location_summary}`);

            let metaBar = null;
            if (metaTags.length > 0 || missingShots > 0) {
                metaBar = document.createElement("div");
                metaBar.style.cssText = `display:flex;align-items:center;gap:8px;flex-wrap:wrap;font-size:${isModal ? "12px" : "8.5px"};color:#94a3b8;`;
                if (metaTags.length > 0) {
                    const mtSpan = document.createElement("span");
                    mtSpan.textContent = metaTags.join(" · ");
                    metaBar.appendChild(mtSpan);
                }
                if (missingShots > 0) {
                    const fillBtn = document.createElement("button");
                    fillBtn.type = "button";
                    fillBtn.className = "ez-mp-ai-fill-btn";
                    fillBtn.textContent = _mpBi(`✨ Fill +${missingShots} shot${missingShots > 1 ? "s" : ""} (Allan Ballan)`, `✨ Fyll ut +${missingShots} shot${missingShots > 1 ? "s" : ""} (Allan Ballan)`);
                    fillBtn.title = _mpBi(
                        `Let Allan Ballan add ${missingShots} continuation shot(s) so the scene matches ${sc.duration_sec}s (${targetBudget}×${stepSec}s)`,
                        `Låt Allan Ballan fylla ut ${missingShots} nya fortsättnings-shot(s) så scenen matchar ${sc.duration_sec}s (${targetBudget}×${stepSec}s)`
                    );
                    fillBtn.style.cssText = `margin-left:auto;background:linear-gradient(90deg,#6b21a8,#a21caf);color:#fdf4ff;border:1px solid #e879f9;border-radius:4px;padding:${isModal ? "4px 10px" : "1px 6px"};font-size:${isModal ? "11.5px" : "8px"};font-weight:bold;cursor:pointer;`;
                    fillBtn.onclick = async () => {
                        if (fillBtn.disabled) return;
                        const origTxt = fillBtn.textContent;
                        fillBtn.disabled = true;
                        fillBtn.textContent = _mpBi("⏳ Allan Ballan writing...", "⏳ Allan Ballan skriver...");
                        setStatus(_mpBi(
                            `✨ Allan Ballan expanding +${missingShots} shot(s) for S${String(idx + 1).padStart(2, "0")}...`,
                            `✨ Allan Ballan fyller ut +${missingShots} shot(s) för S${String(idx + 1).padStart(2, "0")}...`
                        ), "#e879f9");
                        try {
                            const cfg = ezMpCollectActive02And06Settings(node);
                            const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/expand_scene_shots", {
                                method: "POST",
                                headers: { "Content-Type": "application/json" },
                                body: JSON.stringify({
                                    scene_prompt: sc.prompt || "",
                                    target_shots: targetBudget,
                                    scene_duration_sec: Number(sc.duration_sec || 20),
                                    temporal_window_horizon: cfg.temporal_window_horizon,
                                    dialogue_mode: st.vibe_dialogue_mode || "follow_02",
                                    style_target: cfg.style_target,
                                    lighting_ambient: cfg.lighting_ambient,
                                    camera_movement: cfg.camera_movement,
                                    audio_soundtrack_mode: cfg.audio_soundtrack_mode,
                                    content_rating_mode: cfg.content_rating_mode,
                                    vlm_model_name: cfg.vlm_model_name,
                                    lm_studio_endpoint: cfg.lm_studio_endpoint,
                                    compiler_seed: cfg.compiler_seed + idx,
                                    use_llm: true,
                                }),
                            });
                            const data = await resp.json();
                            if (resp.ok && data && data.status === "ok" && data.prompt) {
                                sc.prompt = data.prompt;
                                sc.shot_count = Number(data.shot_count || targetBudget);
                                sc.target_shot_budget = targetBudget;
                                persistState(st);
                                renderCards();
                                const srcLbl = data.backend_used === "deterministic_fallback"
                                    ? _mpBi("structure engine", "strukturmotor")
                                    : (data.allan_ballan_pro ? "Allan Ballan PRO" : _mpBi("local Qwen-LLM", "lokal Qwen-LLM"));
                                setStatus(_mpBi(
                                    `✅ S${String(idx + 1).padStart(2, "0")} expanded with +${(data.added_shots || []).length} shot(s) via ${srcLbl}!`,
                                    `✅ S${String(idx + 1).padStart(2, "0")} utökad med +${(data.added_shots || []).length} shot(s) via ${srcLbl}!`
                                ), "#4ade80");
                            } else {
                                setStatus(_mpBi(
                                    `⚠️ Could not expand shots: ${(data && data.message) || "Unknown error"}`,
                                    `⚠️ Kunde inte fylla ut shots: ${(data && data.message) || "Okänt fel"}`
                                ), "#f87171");
                                fillBtn.disabled = false;
                                fillBtn.textContent = origTxt;
                            }
                        } catch (err) {
                            setStatus(_mpBi(`⚠️ Shot expansion error: ${err.message || err}`, `⚠️ Shot-utfyllnadsfel: ${err.message || err}`), "#f87171");
                            fillBtn.disabled = false;
                            fillBtn.textContent = origTxt;
                        }
                    };
                    metaBar.appendChild(fillBtn);
                }
            }

            const promptVal = sc.prompt || "";
            const estLines = Math.max(
                promptVal.split("\n").length,
                Math.ceil(promptVal.length / (isModal ? 95 : 52))
            );
            const ta = document.createElement("textarea");
            ta.className = "ez-mp-scene-prompt-ta";
            ta.dataset.sceneIdx = String(idx);
            ta.rows = isModal ? Math.max(8, Math.min(20, estLines + 1)) : Math.max(5, Math.min(11, estLines + 1));
            ta.value = promptVal;
            ta.placeholder = "Describe this scene / [Shot 1]..[Shot 4] action & dialogue...";
            ta.style.cssText = isModal
                ? "width:100%;box-sizing:border-box;background:#050811;color:#f8fafc;border:1px solid #26354d;border-radius:6px;padding:12px 14px;font-family:monospace;font-size:14px;line-height:1.58;min-height:190px;resize:vertical;outline:none;overscroll-behavior:contain;"
                : "width:100%;box-sizing:border-box;background:#050811;color:#f8fafc;border:1px solid #26354d;border-radius:4px;padding:7px 9px;font-family:monospace;font-size:11.5px;line-height:1.45;min-height:112px;resize:vertical;outline:none;";
            let _charTagsDirty = false;
            ta.onfocus = () => { ta.style.borderColor = "#38bdf8"; };
            ta.onblur = () => {
                ta.style.borderColor = "#26354d";
                if (_charTagsDirty) {
                    _charTagsDirty = false;
                    renderCards();
                }
            };
            ta.oninput = () => {
                sc.prompt = ta.value;
                sc.shot_count = ezMpSplitPromptPreambleAndShots(ta.value).shots.length;
                const prevCharSig = JSON.stringify([sc.active_characters || [], sc.primary_character_id || "", Boolean(sc.freemium_multi_char_capped)]);
                const isFreeEdit = ezIsSequencerFreemium();
                const liveCh = ezMpExtractCharactersFromPrompt(ta.value, isFreeEdit);
                const resolvedEdit = ezResolveSceneCastIds(sc, st.character_bank, isFreeEdit);
                sc.active_characters = resolvedEdit;
                sc.primary_character_id = resolvedEdit[0] || "";
                sc.freemium_multi_char_capped = liveCh.freemium_multi_char_capped;
                const nextCharSig = JSON.stringify([sc.active_characters || [], sc.primary_character_id || "", Boolean(sc.freemium_multi_char_capped)]);
                if (nextCharSig !== prevCharSig) _charTagsDirty = true;
                persistState(st);
                updateHeaderLocaleAndBadge();
                // Sync sibling textarea in inline/modal without re-rendering & losing cursor focus
                const otherRoot = isModal ? cardsBox : (studioModalCtx && studioModalCtx.cardsBox);
                if (otherRoot) {
                    const siblingTa = otherRoot.querySelector(`textarea.ez-mp-scene-prompt-ta[data-scene-idx="${idx}"]`);
                    if (siblingTa && siblingTa.value !== ta.value) siblingTa.value = ta.value;
                }
                if (studioModalCtx && studioModalCtx.navList) {
                    const navSnippet = studioModalCtx.navList.querySelector(`[data-nav-snippet="${idx}"]`);
                    if (navSnippet) {
                        const cleanSnip = String(ta.value || "").replace(/\s+/g, " ").trim();
                        navSnippet.textContent = cleanSnip ? cleanSnip.slice(0, 48) : _mpBi("(Empty scene)", "(Tom scen)");
                    }
                }
            };

            let pausedBar = null;
            if (pausedList.length > 0) {
                pausedBar = document.createElement("div");
                pausedBar.className = "ez-mp-paused-bar";
                pausedBar.style.cssText = `display:flex;flex-direction:column;gap:5px;background:#1c1406;border:1px solid #b45309;border-radius:5px;padding:${isModal ? "7px 10px" : "5px 7px"};`;
                const pTop = document.createElement("div");
                pTop.style.cssText = `display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:${isModal ? "12px" : "8.5px"};color:#fde68a;`;
                const startP = liveShotCount + 1;
                const endP = liveShotCount + pausedList.length;
                const pLbl = document.createElement("span");
                pLbl.textContent = _mpBi(
                    `⏸️ ${pausedList.length} paused shot${pausedList.length > 1 ? "s" : ""} (Shot ${startP}${endP > startP ? `–${endP}` : ""}) — text preserved`,
                    `⏸️ ${pausedList.length} pausad${pausedList.length > 1 ? "e" : ""} shot${pausedList.length > 1 ? "s" : ""} (Shot ${startP}${endP > startP ? `–${endP}` : ""}) — text bevarad`
                );
                const pPreviewBox = document.createElement("div");
                pPreviewBox.style.cssText = `display:none;flex-direction:column;gap:4px;font-size:${isModal ? "12.5px" : "9px"};color:#fef3c7;background:#0f0a03;border:1px solid #78350f;border-radius:4px;padding:${isModal ? "8px 10px" : "6px"};line-height:1.48;`;
                pausedList.forEach((pTxt, pIdx) => {
                    const row = document.createElement("div");
                    row.textContent = `[Shot ${startP + pIdx}] ${pTxt}`;
                    pPreviewBox.appendChild(row);
                });
                const viewBtn = document.createElement("button");
                viewBtn.type = "button";
                viewBtn.textContent = _mpBi("👁 Show", "👁 Visa");
                viewBtn.style.cssText = `margin-left:auto;background:#451a03;color:#fde68a;border:1px solid #d97706;border-radius:4px;padding:${isModal ? "3px 9px" : "2px 6px"};font-size:${isModal ? "11.5px" : "8.5px"};cursor:pointer;`;
                viewBtn.onclick = () => {
                    const open = pPreviewBox.style.display !== "none";
                    pPreviewBox.style.display = open ? "none" : "flex";
                    viewBtn.textContent = open ? _mpBi("👁 Show", "👁 Visa") : _mpBi("🙈 Hide", "🙈 Dölj");
                };
                const restoreBtn = document.createElement("button");
                restoreBtn.type = "button";
                restoreBtn.className = "ez-mp-restore-paused-btn";
                restoreBtn.textContent = _mpBi("♻️ Restore all", "♻️ Återställ alla");
                restoreBtn.style.cssText = `background:#065f46;color:#d1fae5;border:1px solid #10b981;border-radius:4px;padding:${isModal ? "3px 9px" : "2px 6px"};font-size:${isModal ? "11.5px" : "8.5px"};font-weight:bold;cursor:pointer;`;
                restoreBtn.onclick = () => {
                    const parts = ezMpSplitPromptPreambleAndShots(sc.prompt || "");
                    const combined = parts.shots.concat(pausedList);
                    sc.prompt = ezMpComposePromptFromParts(parts.preamble, combined);
                    sc.paused_shots = [];
                    sc.shot_count = combined.length;
                    persistState(st);
                    renderCards();
                    setStatus(_mpBi(
                        `♻️ Restored all ${pausedList.length} paused shot(s) on S${String(idx + 1).padStart(2, "0")}.`,
                        `♻️ Återställde alla ${pausedList.length} pausade shot(s) på S${String(idx + 1).padStart(2, "0")}.`
                    ), "#4ade80");
                };
                pTop.append(pLbl, viewBtn, restoreBtn);
                pausedBar.append(pTop, pPreviewBox);
            }

            // Scene 01 Direct I2V Guard Notice: warn when Frame 0 is locked at 0% redraw while cast/roles/appearance edits exist
            let s1DirectWarnBar = null;
            if (idx === 0 && sc.continuity_mode === "seamless_i2v_direct") {
                const hasActiveAppNote = resolvedCastCard.some(cid => Boolean(bankObjCard[cid] && String(bankObjCard[cid].appearance_note || "").trim()));
                const hasCastOrRoleEdit = !resolvedCastCard.includes("char_1") || resolvedCastCard.length > 1 || scAnalysis.charOff || scAnalysis.outfitOff || hasActiveAppNote;
                if (hasCastOrRoleEdit) {
                    s1DirectWarnBar = document.createElement("div");
                    s1DirectWarnBar.className = "ez-mp-s1-direct-warn";
                    s1DirectWarnBar.style.cssText = `display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;background:#291a04;border:1px solid #d97706;border-radius:5px;padding:${isModal ? "6px 10px" : "4px 6px"};font-family:monospace;`;
                    const warnTxt = document.createElement("span");
                    warnTxt.textContent = ezTr("mp.s1_direct_i2v_warn", "⚠️ Direct I2V locks Slot 1 as Frame 0 (0% redraw) — character/outfit changes won't alter Frame 0.");
                    warnTxt.style.cssText = `font-size:${isModal ? "11.5px" : "8.5px"};color:#fde68a;line-height:1.35;flex:1;min-width:180px;`;
                    const switchStartBtn = document.createElement("button");
                    switchStartBtn.type = "button";
                    switchStartBtn.textContent = ezTr("mp.s1_switch_start_btn", "Switch S01 → Start (Redraw)");
                    switchStartBtn.style.cssText = `background:#d97706;color:#0f172a;border:1px solid #fbbf24;border-radius:4px;padding:${isModal ? "4px 10px" : "2px 6px"};font-size:${isModal ? "11px" : "8px"};font-weight:bold;cursor:pointer;white-space:nowrap;`;
                    switchStartBtn.onclick = () => {
                        sc.continuity_mode = "start";
                        st.s1_direct_i2v_manual_override = true;
                        persistState(st);
                        renderCards();
                    };
                    s1DirectWarnBar.append(warnTxt, switchStartBtn);
                }
            }

            const cardParts = [topRow, metaToggleBar];
            if (s1DirectWarnBar) cardParts.push(s1DirectWarnBar);
            cardParts.push(metaDrawer);
            if (metaBar) cardParts.push(metaBar);
            cardParts.push(ta);
            if (pausedBar) cardParts.push(pausedBar);
            card.append(...cardParts);
            return card;
        };

        const renderStudioModalContent = (st, sharedOpts) => {
            if (!studioModalCtx) return;
            const m = studioModalCtx;
            if (m.modeSel) m.modeSel.value = st.mode || "image_batch";
            if (m.pidInp) m.pidInp.value = st.project_id || "";
            if (m.vlmSel) m.vlmSel.value = st.vlm_compile_mode || "auto";
            if (m.seedSel) m.seedSel.value = st.global_seed_step || "increment";
            if (m.stitchSel) m.stitchSel.value = st.stitch_transition || "micro_audio_xfade";
            ezSyncDynamicImageModelLabels();
            if (m.contStratSel) m.contStratSel.value = st.continuity_strategy || "auto_location";
            if (m.hgModeSel) m.hgModeSel.value = st.hourglass_pipeline_mode || "auto_smart";
            if (m.hgModeDesc) {
                const hgInfoM = ezDescribeHourglassPipelineMode(st.hourglass_pipeline_mode || "auto_smart");
                m.hgModeDesc.textContent = hgInfoM.text;
                m.hgModeDesc.style.background = hgInfoM.bg;
                m.hgModeDesc.style.borderColor = hgInfoM.bd;
                m.hgModeDesc.style.color = hgInfoM.fg;
            }
            if (m.autoShotSyncChk) m.autoShotSyncChk.checked = st.auto_shot_sync !== false;
            if (m.lockSlot1Chk) m.lockSlot1Chk.checked = st.lock_slot1_character_chain !== false;
            if (m.slotMismatchWarn) {
                ezApplySlotMismatchBanner(m.slotMismatchWarn, ezInspectSlot1VsSlot2Mismatch(), st.lock_slot1_character_chain !== false);
            }
            if (m.s1DirectI2VChk) {
                const s0 = Array.isArray(st.scenes) && st.scenes.length > 0 ? st.scenes[0] : null;
                m.s1DirectI2VChk.checked = Boolean(s0 && s0.continuity_mode === "seamless_i2v_direct");
            }
            if (m.bgmModeSel) m.bgmModeSel.value = st.bgm_routing_mode || "master_stitch";
            if (m.bgmDbInp) m.bgmDbInp.value = String(Number.isFinite(Number(st.bgm_volume_db)) ? Number(st.bgm_volume_db) : -14);

            const rpChoices = sharedOpts.rpChoices;
            const audioChoices = sharedOpts.audioChoices;
            if (m.heroRpSel) {
                m.heroRpSel.innerHTML = "";
                const heroList = rpChoices.includes(st.hero_character_refpack) ? rpChoices : [...rpChoices, st.hero_character_refpack].filter(Boolean);
                heroList.forEach(rp => {
                    const o = document.createElement("option");
                    o.value = rp; o.textContent = rp;
                    if (rp === (st.hero_character_refpack || "Follow [13]")) o.selected = true;
                    m.heroRpSel.appendChild(o);
                });
            }
            if (m.globalBgmSel) {
                m.globalBgmSel.innerHTML = "";
                const curGlobalBgm = st.global_bgm_loop || "Follow [12]";
                const gAudioList = audioChoices.includes(curGlobalBgm) ? audioChoices : [...audioChoices, curGlobalBgm].filter(Boolean);
                gAudioList.forEach(af => {
                    const o = document.createElement("option");
                    o.value = af; o.textContent = af;
                    if (af === curGlobalBgm) o.selected = true;
                    m.globalBgmSel.appendChild(o);
                });
            }

            if (m.navList) {
                m.navList.innerHTML = "";
                const navBank = (st && st.character_bank && typeof st.character_bank === "object") ? st.character_bank : {};
                const navRev = st._charBankRev || 1;
                const slot1Fallback = ezGetSlot1StartImageName();
                (st.scenes || []).forEach((sc, idx) => {
                    const navBtn = document.createElement("button");
                    navBtn.type = "button";
                    const dotColor = sc.status === "done" ? "#22c55e" : (sc.status === "running" ? "#f59e0b" : (sc.status === "error" ? "#ef4444" : "#64748b"));
                    navBtn.style.cssText = `display:flex;align-items:center;gap:8px;width:100%;text-align:left;background:#091020;border:1px solid #1e293b;border-radius:6px;padding:6px 8px;cursor:pointer;font-family:monospace;opacity:${sc.enabled === false ? "0.5" : "1"};`;

                    // Resolve best visual thumbnail for this scene (rendered frame > Scene 01 start image > active CharacterFrame > clean SVG fallback)
                    let thumbUrl = "";
                    let thumbSubLbl = "";
                    let thumbIsFallbackRef = false;
                    const stagedRel = String(sc.staged_input_name || "").trim();
                    if (stagedRel) {
                        const sp = ezSplitInputRelPath(stagedRel);
                        thumbUrl = buildViewUrl(sp.filename, sp.subfolder, "input");
                        thumbSubLbl = sp.filename;
                    } else if (idx === 0 && slot1Fallback) {
                        const sp1 = ezSplitInputRelPath(slot1Fallback);
                        thumbUrl = buildViewUrl(sp1.filename, sp1.subfolder, "input");
                        thumbSubLbl = sp1.filename;
                        thumbIsFallbackRef = true;
                    } else if (st.project_id) {
                        const scChars = ezResolveSceneCastIds(sc, navBank, ezIsSequencerFreemium());
                        const refCid = scChars.find(c => navBank[c] && (navBank[c].frame_path || navBank[c].staged_input_name)) || (navBank.char_1 && (navBank.char_1.frame_path || navBank.char_1.staged_input_name) ? "char_1" : "");
                        if (refCid) {
                            thumbUrl = `/ez_cinematrix/multi_prompt/character_bank/preview?project_id=${encodeURIComponent(st.project_id)}&char_id=${encodeURIComponent(refCid)}&rev=${navRev}`;
                            thumbSubLbl = (navBank[refCid] && navBank[refCid].display_label) || refCid.toUpperCase();
                            thumbIsFallbackRef = true;
                        }
                    }

                    const sTagStr = `S${String(idx + 1).padStart(2, "0")}`;
                    const thumbWrap = document.createElement("div");
                    thumbWrap.style.cssText = `width:42px;height:42px;border-radius:5px;overflow:hidden;background:#060a14;border:1px solid ${stagedRel ? "#22c55e" : "#263248"};flex-shrink:0;display:flex;align-items:center;justify-content:center;position:relative;`;
                    if (thumbUrl) {
                        const tImg = document.createElement("img");
                        tImg.src = thumbUrl;
                        tImg.alt = `${sTagStr} preview`;
                        tImg.loading = "lazy";
                        tImg.decoding = "async";
                        tImg.referrerPolicy = "no-referrer";
                        tImg.style.cssText = `width:100%;height:100%;object-fit:cover;display:block;opacity:${thumbIsFallbackRef ? "0.84" : "1"};cursor:zoom-in;`;
                        tImg.title = ezTr("mp.picker_zoom_tip", "Click to enlarge preview");
                        tImg.onerror = () => {
                            thumbWrap.innerHTML = "";
                            thumbWrap.appendChild(ezCreateThumbFallbackSvg(sTagStr));
                        };
                        thumbWrap.onclick = (ev) => {
                            ev.stopPropagation();
                            ezOpenImageLightbox({
                                src: thumbUrl,
                                title: `${sTagStr} · ${sc.duration_sec || 10}s`,
                                subtitle: thumbSubLbl,
                            });
                        };
                        thumbWrap.appendChild(tImg);
                    } else {
                        thumbWrap.appendChild(ezCreateThumbFallbackSvg(sTagStr));
                    }

                    const textWrap = document.createElement("div");
                    textWrap.style.cssText = "display:flex;flex-direction:column;gap:3px;min-width:0;flex:1;";
                    const topN = document.createElement("div");
                    topN.style.cssText = "display:flex;align-items:center;gap:6px;font-size:12px;font-weight:bold;color:#e2e8f0;";
                    const dot = document.createElement("span");
                    dot.style.cssText = `width:7px;height:7px;border-radius:50%;background:${dotColor};display:inline-block;flex-shrink:0;`;
                    const sLbl = document.createElement("span");
                    sLbl.textContent = sTagStr;
                    sLbl.style.color = "#38bdf8";
                    const dLbl = document.createElement("span");
                    dLbl.textContent = `${sc.duration_sec || 10}s`;
                    dLbl.style.cssText = "margin-left:auto;color:#fbbf24;font-size:11.5px;font-variant-numeric:tabular-nums;";
                    topN.append(dot, sLbl, dLbl);
                    const snip = document.createElement("div");
                    snip.dataset.navSnippet = String(idx);
                    const cleanSnip = String(sc.prompt || "").replace(/\s+/g, " ").trim();
                    snip.textContent = cleanSnip ? cleanSnip.slice(0, 48) : "(Tom scen)";
                    snip.style.cssText = "font-size:10.5px;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;";
                    textWrap.append(topN, snip);
                    navBtn.append(thumbWrap, textWrap);
                    navBtn.onclick = () => {
                        const targetCard = m.cardsBox && m.cardsBox.querySelector(`.ez-mp-modal-scene-card[data-scene-idx="${idx}"]`);
                        if (targetCard) {
                            targetCard.scrollIntoView({ behavior: "smooth", block: "start" });
                            const tta = targetCard.querySelector("textarea.ez-mp-scene-prompt-ta");
                            if (tta) setTimeout(() => tta.focus(), 140);
                        }
                    };
                    m.navList.appendChild(navBtn);
                });
                if (!st.scenes || st.scenes.length === 0) {
                    const emptyNav = document.createElement("div");
                    emptyNav.style.cssText = "font-size:11.5px;color:#64748b;padding:8px;text-align:center;";
                    emptyNav.textContent = _mpBi("No scenes yet — click + Add Scene or ✨ Vibe Script", "Inga scener ännu — klicka + Add Scene eller ✨ Vibe Script");
                    m.navList.appendChild(emptyNav);
                }
            }

            const renderCharacterBankStrip = (stObj, containerEl) => {
                if (!containerEl) return;
                const isFree = ezIsSequencerFreemium();
                const bank = (stObj && stObj.character_bank && typeof stObj.character_bank === "object") ? stObj.character_bank : {};
                const charIdSet = new Set(Object.keys(bank));
                (stObj.scenes || []).forEach(scItem => {
                    const info = ezMpExtractCharactersFromPrompt(scItem && scItem.prompt, isFree);
                    (info.active_characters || []).forEach(cid => charIdSet.add(cid));
                });
                if (charIdSet.size === 0) charIdSet.add("char_1");
                let orderedIds = Array.from(charIdSet).sort((a, b) => {
                    const na = parseInt(a.replace(/\D+/g, ""), 10) || 1;
                    const nb = parseInt(b.replace(/\D+/g, ""), 10) || 1;
                    return na - nb;
                });
                if (isFree) orderedIds = ["char_1"];

                const rev = stObj._charBankRev || 1;
                containerEl.innerHTML = "";
                containerEl.style.cssText = "display:flex;flex-direction:column;gap:8px;background:#0c0f17;border:1px solid #1f2937;border-radius:8px;padding:10px 12px;";

                const hdrRow = document.createElement("div");
                hdrRow.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;";
                const hdrTitle = document.createElement("div");
                hdrTitle.style.cssText = "display:flex;align-items:center;gap:8px;font-size:12px;font-weight:bold;color:#22d3ee;";
                hdrTitle.innerHTML = `<span>🧬 ${ezEscHtml(ezTr("mp.cb_title", "CHARACTER BANK (CharacterFrame ≠ Last Frame)"))}</span>`
                    + `<span style="font-size:10.5px;font-weight:normal;color:#94a3b8;">${ezEscHtml(ezTr("mp.cb_subtitle", "Tags: <Character 1>, <Subject 1>, <Main_Subject 1>"))}</span>`;
                const hdrBtns = document.createElement("div");
                hdrBtns.style.cssText = "display:flex;align-items:center;gap:6px;";

                const syncBtn = document.createElement("button");
                syncBtn.type = "button";
                syncBtn.textContent = ezTr("mp.cb_sync_btn", "🔄 Sync");
                syncBtn.style.cssText = "background:#111827;color:#cbd5e1;border:1px solid #334155;border-radius:4px;padding:3px 9px;font-size:11px;cursor:pointer;";
                syncBtn.onclick = () => { ezFetchCharacterBank(stObj); };
                hdrBtns.appendChild(syncBtn);

                if (!isFree) {
                    const addCharBtn = document.createElement("button");
                    addCharBtn.type = "button";
                    addCharBtn.textContent = ezTr("mp.cb_add_char", "+ Character");
                    addCharBtn.style.cssText = "background:#083344;color:#67e8f9;border:1px solid #0891b2;border-radius:4px;padding:3px 9px;font-size:11px;font-weight:bold;cursor:pointer;";
                    addCharBtn.onclick = () => {
                        let nextNum = 2;
                        const usedNums = new Set(orderedIds.map(c => parseInt(c.replace(/\D+/g, ""), 10) || 1));
                        while (usedNums.has(nextNum) && nextNum < 16) nextNum += 1;
                        if (usedNums.has(nextNum)) return;
                        const nextCid = `char_${nextNum}`;
                        const nextLabel = `Character ${nextNum}`;
                        stObj.character_bank = Object.assign({}, bank, {
                            [nextCid]: {
                                char_id: nextCid,
                                display_label: nextLabel,
                                appearance_note: "",
                                frame_path: "",
                                staged_input_name: "",
                                source_scene_id: "",
                                timestamp_sec: 0,
                                quality_score: 0,
                                pinned: false,
                            },
                        });
                        persistState(stObj);
                        renderCards();
                        if (stObj.project_id) {
                            ezSetCharacterBankFrame(stObj, nextCid, "", "add", { display_label: nextLabel, appearance_note: "" });
                        }
                    };
                    hdrBtns.appendChild(addCharBtn);
                }
                hdrRow.append(hdrTitle, hdrBtns);
                containerEl.appendChild(hdrRow);

                if (stObj && stObj._charBankNotice && stObj._charBankNotice.text) {
                    const nObj = stObj._charBankNotice;
                    const nType = String(nObj.type || "ok");
                    const nStyleMap = {
                        loading: { bg: "#0c1b33", bd: "#0284c7", fg: "#7dd3fc" },
                        ok: { bg: "#052e1c", bd: "#10b981", fg: "#6ee7b7" },
                        error: { bg: "#3b0a0a", bd: "#ef4444", fg: "#fca5a5" },
                    };
                    const nc = nStyleMap[nType] || nStyleMap.ok;
                    const noticeEl = document.createElement("div");
                    noticeEl.className = "ez-mp-cb-notice";
                    noticeEl.style.cssText = `display:flex;align-items:center;justify-content:space-between;gap:8px;padding:5px 9px;border-radius:5px;background:${nc.bg};border:1px solid ${nc.bd};color:${nc.fg};font-size:11px;line-height:1.35;`;
                    const noticeTxt = document.createElement("span");
                    noticeTxt.textContent = String(nObj.text);
                    noticeEl.appendChild(noticeTxt);
                    if (nType !== "loading") {
                        const dismissBtn = document.createElement("button");
                        dismissBtn.type = "button";
                        dismissBtn.textContent = "✕";
                        dismissBtn.style.cssText = `background:transparent;color:${nc.fg};border:none;cursor:pointer;font-size:11px;padding:0 3px;flex-shrink:0;`;
                        dismissBtn.onclick = () => {
                            stObj._charBankNotice = null;
                            renderCards();
                        };
                        noticeEl.appendChild(dismissBtn);
                    }
                    containerEl.appendChild(noticeEl);
                }

                const strip = document.createElement("div");
                strip.style.cssText = "display:flex;align-items:stretch;gap:10px;overflow-x:auto;padding-bottom:2px;";

                if (!stObj._charBankEditMap || typeof stObj._charBankEditMap !== "object") {
                    stObj._charBankEditMap = {};
                }

                orderedIds.forEach(cid => {
                    const entry = bank[cid] || {};
                    const num = cid.replace(/^char_/i, "") || "1";
                    const isHero1 = cid === "char_1";
                    const hasFrame = Boolean(entry.frame_path || entry.staged_input_name);
                    const isPinned = Boolean(entry.pinned && !isFree);
                    const appearanceNote = String(entry.appearance_note || "").trim();
                    const isEditing = Boolean(stObj._charBankEditMap[cid] && !isFree);
                    const borderCol = isPinned ? "#f59e0b" : (hasFrame ? "#22d3ee" : "#334155");

                    const cardEl = document.createElement("div");
                    cardEl.style.cssText = `display:flex;flex-direction:column;gap:6px;min-width:268px;max-width:330px;background:#090d16;border:1px solid ${borderCol};border-radius:7px;padding:7px 9px;box-sizing:border-box;flex-shrink:0;`;

                    const topRow = document.createElement("div");
                    topRow.style.cssText = "display:flex;align-items:center;gap:10px;";

                    const openPickerForChar = () => {
                        if (isFree) {
                            setStatus(ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO."), "#c084fc");
                            return;
                        }
                        ezOpenThumbnailImagePicker({
                            charLabel: entry.display_label || `Character ${num}`,
                            currentName: String(entry.staged_input_name || ""),
                            onSelect: (chosen) => {
                                if (chosen) ezSetCharacterBankFrame(stObj, cid, chosen, "set");
                            },
                        });
                    };

                    const thumbBox = document.createElement("div");
                    thumbBox.style.cssText = `width:56px;height:56px;border-radius:6px;overflow:hidden;background:#0f172a;border:1px ${hasFrame ? "solid" : "dashed"} ${borderCol};display:flex;align-items:center;justify-content:center;flex-shrink:0;position:relative;cursor:${hasFrame ? "zoom-in" : (!isFree ? "pointer" : "default")};`;
                    if (hasFrame && stObj.project_id) {
                        const charPreviewUrl = `/ez_cinematrix/multi_prompt/character_bank/preview?project_id=${encodeURIComponent(stObj.project_id)}&char_id=${encodeURIComponent(cid)}&rev=${rev}`;
                        const stagedRelFb = String(entry.staged_input_name || "").trim();
                        let fallbackPreviewUrl = "";
                        if (stagedRelFb) {
                            const spFb = ezSplitInputRelPath(stagedRelFb);
                            fallbackPreviewUrl = buildViewUrl(spFb.filename, spFb.subfolder, "input") + `&_rev=${rev}`;
                        }
                        let activePreviewUrl = charPreviewUrl;
                        let triedFallback = false;
                        const img = document.createElement("img");
                        img.src = charPreviewUrl;
                        img.alt = entry.display_label || `Character ${num}`;
                        img.referrerPolicy = "no-referrer";
                        img.title = ezTr("mp.picker_zoom_tip", "Click to enlarge preview");
                        img.style.cssText = "width:100%;height:100%;object-fit:cover;display:block;cursor:zoom-in;";
                        img.onerror = () => {
                            if (!triedFallback && fallbackPreviewUrl) {
                                triedFallback = true;
                                activePreviewUrl = fallbackPreviewUrl;
                                img.src = fallbackPreviewUrl;
                                return;
                            }
                            thumbBox.innerHTML = "";
                            thumbBox.appendChild(ezCreateThumbFallbackSvg(""));
                        };
                        thumbBox.onclick = (ev) => {
                            ev.stopPropagation();
                            ezOpenImageLightbox({
                                src: activePreviewUrl,
                                title: entry.display_label || `Character ${num}`,
                                subtitle: isPinned ? ezTr("mp.cb_badge_locked", "PINNED") : ezTr("mp.cb_badge_auto", "AUTO"),
                            });
                        };
                        thumbBox.appendChild(img);
                    } else {
                        thumbBox.title = !isFree
                            ? ezTr("mp.cb_replace_tip", "Pick or upload a reference image with thumbnail preview")
                            : "";
                        thumbBox.appendChild(ezCreateThumbFallbackSvg(""));
                        if (!isFree) {
                            thumbBox.onmouseenter = () => { thumbBox.style.borderColor = "#38bdf8"; thumbBox.style.background = "#132238"; };
                            thumbBox.onmouseleave = () => { thumbBox.style.borderColor = borderCol; thumbBox.style.background = "#0f172a"; };
                            thumbBox.onclick = (ev) => {
                                ev.stopPropagation();
                                openPickerForChar();
                            };
                        }
                    }

                    const infoCol = document.createElement("div");
                    infoCol.style.cssText = "display:flex;flex-direction:column;gap:4px;min-width:0;flex:1;";

                    const nameRow = document.createElement("div");
                    nameRow.style.cssText = "display:flex;align-items:center;justify-content:space-between;gap:5px;";
                    const nameLeft = document.createElement("div");
                    nameLeft.style.cssText = "display:flex;align-items:center;gap:4px;min-width:0;flex:1;";
                    const nameLbl = document.createElement("span");
                    nameLbl.textContent = entry.display_label || `Character ${num}`;
                    nameLbl.title = entry.display_label || `Character ${num}`;
                    nameLbl.style.cssText = `font-size:11.5px;font-weight:bold;color:${isPinned ? "#fde68a" : "#e2e8f0"};white-space:nowrap;overflow:hidden;text-overflow:ellipsis;`;
                    nameLeft.appendChild(nameLbl);

                    if (!isFree) {
                        const editBtn = document.createElement("button");
                        editBtn.type = "button";
                        editBtn.textContent = "✏️";
                        editBtn.title = ezTr("mp.cb_btn_edit", "Edit name & appearance cue");
                        editBtn.style.cssText = `background:${isEditing ? "#1e3a5f" : "transparent"};color:#94a3b8;border:1px solid ${isEditing ? "#38bdf8" : "transparent"};border-radius:3px;padding:0 3px;font-size:10px;line-height:1.3;cursor:pointer;flex-shrink:0;`;
                        editBtn.onmouseenter = () => { editBtn.style.borderColor = "#38bdf8"; editBtn.style.color = "#e2e8f0"; };
                        editBtn.onmouseleave = () => { if (!isEditing) { editBtn.style.borderColor = "transparent"; editBtn.style.color = "#94a3b8"; } };
                        editBtn.onclick = (ev) => {
                            ev.stopPropagation();
                            stObj._charBankEditMap[cid] = !isEditing;
                            renderCards();
                        };
                        nameLeft.appendChild(editBtn);
                    }

                    const nameRight = document.createElement("div");
                    nameRight.style.cssText = "display:flex;align-items:center;gap:4px;flex-shrink:0;";
                    const stateBadge = document.createElement("span");
                    stateBadge.textContent = isPinned
                        ? ezTr("mp.cb_badge_locked", "🔒 PINNED")
                        : (isFree ? ezTr("mp.cb_badge_auto_free", "AUTO HERO") : ezTr("mp.cb_badge_auto", "AUTO"));
                    stateBadge.style.cssText = `font-size:9.5px;font-weight:bold;padding:1px 5px;border-radius:3px;background:${isPinned ? "#451a03" : "#082f49"};color:${isPinned ? "#fbbf24" : "#67e8f9"};border:1px solid ${isPinned ? "#f59e0b" : "#0891b2"};white-space:nowrap;`;
                    nameRight.appendChild(stateBadge);

                    if (!isHero1 || hasFrame || isPinned || Boolean(appearanceNote)) {
                        const delBtn = document.createElement("button");
                        delBtn.type = "button";
                        delBtn.className = "ez-mp-cb-del-btn";
                        delBtn.textContent = "✕";
                        delBtn.title = isHero1
                            ? ezTr("mp.cb_btn_clear", "Clear Character 1 frame")
                            : ezTr("mp.cb_btn_delete", "Remove character");
                        delBtn.style.cssText = "background:#2a0a0a;color:#fca5a5;border:1px solid #7f1d1d;border-radius:3px;width:19px;height:18px;font-size:10px;font-weight:bold;line-height:1;cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0;flex-shrink:0;";
                        delBtn.onmouseenter = () => { delBtn.style.background = "#7f1d1d"; delBtn.style.color = "#fff"; delBtn.style.borderColor = "#ef4444"; };
                        delBtn.onmouseleave = () => { delBtn.style.background = "#2a0a0a"; delBtn.style.color = "#fca5a5"; delBtn.style.borderColor = "#7f1d1d"; };
                        delBtn.onclick = (ev) => {
                            ev.stopPropagation();
                            delete stObj._charBankEditMap[cid];
                            ezDeleteCharacterBankEntry(stObj, cid);
                        };
                        nameRight.appendChild(delBtn);
                    }
                    nameRow.append(nameLeft, nameRight);

                    const metaLine = document.createElement("div");
                    metaLine.style.cssText = "font-size:10px;color:#94a3b8;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-variant-numeric:tabular-nums;";
                    if (appearanceNote) {
                        metaLine.textContent = `✨ ${appearanceNote}`;
                        metaLine.title = appearanceNote;
                        metaLine.style.color = "#cbd5e1";
                    } else if (hasFrame) {
                        const scSrc = entry.source_scene_id === "manual_pin"
                            ? ezTr("mp.cb_src_manual", "Manual Reference")
                            : `${String(entry.source_scene_id || "scene").toUpperCase()} · ${Number(entry.timestamp_sec || 0).toFixed(1)}s`;
                        const qTxt = Number(entry.quality_score || 0) > 0 ? ` · Q:${Number(entry.quality_score).toFixed(2)}` : "";
                        metaLine.textContent = `${scSrc}${qTxt}`;
                    } else {
                        metaLine.textContent = ezTr("mp.cb_waiting", "Pick image or auto-capture on render");
                    }

                    const actRow = document.createElement("div");
                    actRow.style.cssText = "display:flex;align-items:center;gap:4px;flex-wrap:wrap;";

                    if (!isFree) {
                        const repBtn = document.createElement("button");
                        repBtn.type = "button";
                        repBtn.textContent = hasFrame
                            ? ezTr("mp.cb_replace_opt", "🖼️ Replace...")
                            : ezTr("mp.cb_btn_choose", "🖼️ Choose Image...");
                        repBtn.title = ezTr("mp.cb_replace_tip", "Pick or upload a reference image with thumbnail preview");
                        repBtn.style.cssText = hasFrame
                            ? "background:#06080f;color:#93c5fd;border:1px solid #334155;border-radius:4px;padding:2px 8px;font-size:10.5px;font-weight:600;cursor:pointer;white-space:nowrap;"
                            : "background:#083344;color:#67e8f9;border:1px solid #0891b2;border-radius:4px;padding:2px 8px;font-size:10.5px;font-weight:600;cursor:pointer;white-space:nowrap;";
                        repBtn.onmouseenter = () => { repBtn.style.borderColor = "#38bdf8"; repBtn.style.background = "#0f172a"; };
                        repBtn.onmouseleave = () => {
                            repBtn.style.borderColor = hasFrame ? "#334155" : "#0891b2";
                            repBtn.style.background = hasFrame ? "#06080f" : "#083344";
                        };
                        repBtn.onclick = openPickerForChar;
                        actRow.appendChild(repBtn);

                        if (hasFrame) {
                            const hasCharPack = Boolean(entry.refpack_file && String(entry.refpack_file).trim());
                            const isManualRefChar = entry.source_scene_id === "manual_pin" || /_manual_pin_.*_char_frame\.png$/i.test(String(entry.staged_input_name || ""));
                            if (!isHero1 || isManualRefChar) {
                                const packBtn = document.createElement("button");
                                packBtn.type = "button";
                                packBtn.className = "ez-mp-cb-pack-btn";
                                packBtn.textContent = hasCharPack
                                    ? ezTr("mp.cb_pack_ready", "🧬 ✓ Pack")
                                    : ezTr("mp.cb_btn_pack", "🧬 Pack");
                                packBtn.title = hasCharPack
                                    ? `${entry.refpack_file} (${_mpBi("click to rebuild MiniMax-H3 RefPack", "klicka för att bygga om MiniMax-H3 RefPack")})`
                                    : _mpBi("Encode MiniMax-H3 RefPack for 2-character scenes (Pack B) & solo scenes", "Koda MiniMax-H3 RefPack för 2-karaktärsscener (Pack B) & soloscener");
                                packBtn.style.cssText = hasCharPack
                                    ? "background:#052e1c;color:#6ee7b7;border:1px solid #10b981;border-radius:4px;padding:2px 7px;font-size:10px;font-weight:bold;cursor:pointer;white-space:nowrap;"
                                    : "background:#1e1038;color:#d8b4fe;border:1px solid #7c3aed;border-radius:4px;padding:2px 7px;font-size:10px;font-weight:bold;cursor:pointer;white-space:nowrap;";
                                packBtn.onclick = async (ev) => {
                                    ev.stopPropagation();
                                    packBtn.disabled = true;
                                    try {
                                        await ezBuildCharacterBankRefPack(stObj, cid);
                                    } finally {
                                        packBtn.disabled = false;
                                    }
                                };
                                actRow.appendChild(packBtn);
                            }

                            const pinBtn = document.createElement("button");
                            pinBtn.type = "button";
                            pinBtn.textContent = isPinned
                                ? ezTr("mp.cb_btn_unlock", "🔓 Unlock")
                                : ezTr("mp.cb_btn_pin", "🔓 Pin");
                            pinBtn.title = isPinned
                                ? _mpBi("Pinned (click to unlock auto-update — you can still Replace image anytime)", "Låst bild (klicka för att låsa upp — du kan ändå byta bild när som helst)")
                                : _mpBi("Unlocked AUTO (click to pin this reference image)", "Olåst AUTO (klicka för att fästa denna referensbild)");
                            pinBtn.style.cssText = `background:${isPinned ? "#78350f" : "#111827"};color:${isPinned ? "#fef3c7" : "#cbd5e1"};border:1px solid ${isPinned ? "#f59e0b" : "#334155"};border-radius:4px;padding:2px 7px;font-size:10.5px;font-weight:bold;cursor:pointer;`;
                            pinBtn.onclick = () => { ezToggleCharacterPin(stObj, cid, !isPinned); };
                            actRow.appendChild(pinBtn);
                        }

                        if (isPinned) {
                            const rstBtn = document.createElement("button");
                            rstBtn.type = "button";
                            rstBtn.textContent = ezTr("mp.cb_btn_reset", "↺ Auto");
                            rstBtn.style.cssText = "background:#0f172a;color:#94a3b8;border:1px solid #334155;border-radius:4px;padding:2px 6px;font-size:10px;cursor:pointer;";
                            rstBtn.onclick = () => { ezSetCharacterBankFrame(stObj, cid, "", "reset"); };
                            actRow.appendChild(rstBtn);
                        }
                    } else if (hasFrame) {
                        const pinBtn = document.createElement("button");
                        pinBtn.type = "button";
                        pinBtn.textContent = ezTr("mp.cb_btn_pin", "🔓 Pin");
                        pinBtn.style.cssText = "background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:4px;padding:2px 7px;font-size:10.5px;font-weight:bold;cursor:pointer;";
                        pinBtn.onclick = () => { ezToggleCharacterPin(stObj, cid, true); };
                        actRow.appendChild(pinBtn);
                    }

                    // VLM Character & Wardrobe Caption + Full-Body Sheet buttons (available on Hero Character 1 & any pinned character)
                    const canCaptionChar = Boolean(hasFrame || (isHero1 && ezResolveSlot1HeroCharacterImage()));
                    if (canCaptionChar) {
                        const hasLockedSheet = Boolean(entry.sheet_views && Object.keys(entry.sheet_views).length >= 2);
                        const hasVlmLock = Boolean(appearanceNote && (entry.hair_lock || entry.outfit_lock || entry.vlm_caption_source));
                        const capBtn = document.createElement("button");
                        capBtn.type = "button";
                        capBtn.textContent = hasVlmLock
                            ? _mpBi("🔒 VLM Locked", "🔒 VLM Låst")
                            : _mpBi("🔍 Caption", "🔍 VLM Caption");
                        capBtn.title = _mpBi(
                            "Inspect reference image with VLM to lock hair length, eyes, accessories, art style & full-body outfit across all Hard Cuts",
                            "Analysera referensbilden med VLM för att låsa hårlängd, ögon, accessoarer, stil & helkroppskläder över alla Hard Cuts"
                        );
                        capBtn.style.cssText = hasVlmLock
                            ? "background:#052e1c;color:#6ee7b7;border:1px solid #10b981;border-radius:4px;padding:2px 7px;font-size:10px;font-weight:bold;cursor:pointer;white-space:nowrap;"
                            : "background:#0c2340;color:#7dd3fc;border:1px solid #0284c7;border-radius:4px;padding:2px 7px;font-size:10px;font-weight:bold;cursor:pointer;white-space:nowrap;";
                        capBtn.onclick = async (ev) => {
                            ev.stopPropagation();
                            capBtn.disabled = true;
                            try {
                                await ezRunVlmCharacterCaption(stObj, cid);
                            } finally {
                                capBtn.disabled = false;
                            }
                        };
                        actRow.appendChild(capBtn);

                        const sheetBtn = document.createElement("button");
                        sheetBtn.type = "button";
                        sheetBtn.textContent = hasLockedSheet
                            ? _mpBi("🧬 4-View ✓", "🧬 4-Vy ✓")
                            : _mpBi("🧬 Sheet→Pack", "🧬 Sheet→Pack");
                        sheetBtn.title = _mpBi(
                            "Generate 3 full-body turnaround views (Front / 3/4 Outfit / Profile) from Slot 1, bake Multi-Slot Hero RefPack (character + outfit) & optional LoRA dataset",
                            "Generera 3 helkroppsvyer (Fram / 3/4 Kläder / Profil) från Slot 1, baka Multi-Slot Hero RefPack (character + outfit) & valfri LoRA-export"
                        );
                        sheetBtn.style.cssText = hasLockedSheet
                            ? "background:#172554;color:#93c5fd;border:1px solid #3b82f6;border-radius:4px;padding:2px 7px;font-size:10px;font-weight:bold;cursor:pointer;white-space:nowrap;"
                            : "background:#2e1065;color:#e9d5ff;border:1px solid #9333ea;border-radius:4px;padding:2px 7px;font-size:10px;font-weight:bold;cursor:pointer;white-space:nowrap;";
                        sheetBtn.onclick = (ev) => {
                            ev.stopPropagation();
                            ezOpenFullBodyCharacterSheetModal(stObj, cid);
                        };
                        actRow.appendChild(sheetBtn);
                    }

                    infoCol.append(nameRow, metaLine, actRow);
                    topRow.append(thumbBox, infoCol);
                    cardEl.appendChild(topRow);

                    if (isEditing) {
                        const editBox = document.createElement("div");
                        editBox.style.cssText = "display:flex;flex-direction:column;gap:5px;padding-top:6px;border-top:1px solid #1e293b;";
                        const nameInp = document.createElement("input");
                        nameInp.type = "text";
                        nameInp.value = entry.display_label || `Character ${num}`;
                        nameInp.placeholder = `Character ${num}`;
                        nameInp.style.cssText = "width:100%;background:#060a14;color:#f1f5f9;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:11px;box-sizing:border-box;outline:none;";
                        const appInp = document.createElement("input");
                        appInp.type = "text";
                        appInp.value = appearanceNote;
                        appInp.placeholder = ezTr("mp.cb_appearance_ph", "Appearance / hair / outfit cue (optional)...");
                        appInp.style.cssText = "width:100%;background:#060a14;color:#f1f5f9;border:1px solid #334155;border-radius:4px;padding:4px 7px;font-size:11px;box-sizing:border-box;outline:none;";
                        const editBtns = document.createElement("div");
                        editBtns.style.cssText = "display:flex;justify-content:flex-end;gap:5px;";
                        const cancelEdit = document.createElement("button");
                        cancelEdit.type = "button";
                        cancelEdit.textContent = ezTr("mp.picker_close", "Close");
                        cancelEdit.style.cssText = "background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:4px;padding:2px 8px;font-size:10.5px;cursor:pointer;";
                        cancelEdit.onclick = () => {
                            stObj._charBankEditMap[cid] = false;
                            renderCards();
                        };
                        const saveEdit = document.createElement("button");
                        saveEdit.type = "button";
                        saveEdit.textContent = _mpBi("✓ Save", "✓ Spara");
                        saveEdit.style.cssText = "background:#0ea5e9;color:#020617;border:none;border-radius:4px;padding:2px 9px;font-size:10.5px;font-weight:bold;cursor:pointer;";
                        saveEdit.onclick = () => {
                            const newLbl = String(nameInp.value || "").trim() || `Character ${num}`;
                            const newNote = String(appInp.value || "").trim();
                            stObj.character_bank = Object.assign({}, bank, {
                                [cid]: Object.assign({}, entry, {
                                    char_id: cid,
                                    display_label: newLbl,
                                    appearance_note: newNote,
                                }),
                            });
                            stObj._charBankEditMap[cid] = false;
                            persistState(stObj);
                            renderCards();
                            if (stObj.project_id) {
                                ezSetCharacterBankFrame(stObj, cid, "", "update_meta", { display_label: newLbl, appearance_note: newNote });
                            }
                        };
                        editBtns.append(cancelEdit, saveEdit);
                        editBox.append(nameInp, appInp, editBtns);
                        cardEl.appendChild(editBox);
                    }

                    strip.appendChild(cardEl);
                });

                if (isFree) {
                    const proCard = document.createElement("div");
                    proCard.style.cssText = "display:flex;flex-direction:column;justify-content:center;gap:4px;min-width:240px;background:#160c24;border:1px dashed #a855f7;border-radius:7px;padding:8px 11px;cursor:pointer;flex-shrink:0;";
                    proCard.innerHTML = `<div style="font-size:11.5px;font-weight:bold;color:#e9d5ff;">⭐ ${ezEscHtml(ezTr("mp.cb_pro_card_title", "PRO Multi-Character Bank"))}</div>`
                        + `<div style="font-size:10px;color:#c4b5fd;line-height:1.35;">${ezEscHtml(ezTr("mp.cb_pro_card_desc", "Unlock <Character 2..N>, InsightFace multi-face matching, and Lock/Pin gallery."))}</div>`;
                    proCard.onclick = () => {
                        setStatus(ezTr("mp.cb_pro_pin_hint", "⭐ PRO Feature: CharacterFrame Lock/Pin & Multi-Character Bank (<Character 2..N>) are unlocked in EZ Cinematrix PRO."), "#c084fc");
                    };
                    strip.appendChild(proCard);
                }

                containerEl.appendChild(strip);
            };

            if (m.charBankBox) {
                renderCharacterBankStrip(st, m.charBankBox);
            }

            if (m.cardsBox) {
                const prevScroll = m.cardsBox.scrollTop;
                m.cardsBox.innerHTML = "";
                if (!st.scenes || st.scenes.length === 0) {
                    const emptyBox = document.createElement("div");
                    emptyBox.style.cssText = "background:#0b1220;border:1px dashed #334155;border-radius:8px;padding:42px 24px;text-align:center;color:#94a3b8;font-size:14px;";
                    emptyBox.innerHTML = _mpBi(
                        "📋 <b>No scenes in queue yet.</b><br/><span style='font-size:12.5px;color:#64748b;'>Click <b>+ Add Scene</b>, <b>✨ Vibe Script</b>, <b>📋 Paste Script</b> or <b>📥 From [02]</b> in the toolbar above.</span>",
                        "📋 <b>Inga scener i kön ännu.</b><br/><span style='font-size:12.5px;color:#64748b;'>Klicka <b>+ Add Scene</b>, <b>✨ Vibe Script</b>, <b>📋 Paste Script</b> eller <b>📥 From [02]</b> i verktygsraden ovan.</span>"
                    );
                    m.cardsBox.appendChild(emptyBox);
                } else {
                    st.scenes.forEach((sc, idx) => {
                        m.cardsBox.appendChild(buildSceneCardElement(st, sc, idx, Object.assign({}, sharedOpts, { isModal: true })));
                    });
                }
                m.cardsBox.scrollTop = prevScroll;
            }
            if (st.master_video_info) showMasterVideo(st.master_video_info);
            if (lastStatusState.msg && m.statusEl) {
                m.statusEl.textContent = lastStatusState.msg;
                m.statusEl.style.color = lastStatusState.color;
            }
            syncRunButtonsUi(Boolean(EZ_MULTI_PROMPT_RUNNER_STATE.running));
        };

        const renderCards = () => {
            const st = node._ezMpState || makeDefaultState();
            if (ezAutoSyncScene01DirectI2V(st)) persistState(st);
            if (modeSel) modeSel.value = st.mode || "image_batch";
            if (pidInp) pidInp.value = st.project_id || "";
            if (vlmSel) vlmSel.value = st.vlm_compile_mode || "auto";
            if (seedSel) seedSel.value = st.global_seed_step || "increment";
            if (stitchSel) stitchSel.value = st.stitch_transition || "micro_audio_xfade";
            ezSyncDynamicImageModelLabels();
            if (contStratSel) contStratSel.value = st.continuity_strategy || "auto_location";
            if (hgModeSel) hgModeSel.value = st.hourglass_pipeline_mode || "auto_smart";
            if (hgModeDesc) {
                const hgInfo = ezDescribeHourglassPipelineMode(st.hourglass_pipeline_mode || "auto_smart");
                hgModeDesc.textContent = hgInfo.text;
                hgModeDesc.style.background = hgInfo.bg;
                hgModeDesc.style.borderColor = hgInfo.bd;
                hgModeDesc.style.color = hgInfo.fg;
            }
            if (autoShotSyncChk) autoShotSyncChk.checked = st.auto_shot_sync !== false;
            if (vibeCountInp && st.vibe_scene_count) vibeCountInp.value = String(st.vibe_scene_count);
            if (vibeDurSel && st.vibe_scene_duration_mode) vibeDurSel.value = String(st.vibe_scene_duration_mode);
            if (vibeDlgSel && st.vibe_dialogue_mode) vibeDlgSel.value = String(st.vibe_dialogue_mode);
            if (lockSlot1Chk) lockSlot1Chk.checked = st.lock_slot1_character_chain !== false;
            if (slotMismatchWarn) {
                ezApplySlotMismatchBanner(slotMismatchWarn, ezInspectSlot1VsSlot2Mismatch(), st.lock_slot1_character_chain !== false);
            }
            if (s1DirectI2VChk) {
                const s0 = Array.isArray(st.scenes) && st.scenes.length > 0 ? st.scenes[0] : null;
                s1DirectI2VChk.checked = Boolean(s0 && s0.continuity_mode === "seamless_i2v_direct");
            }
            if (bgmModeSel) bgmModeSel.value = st.bgm_routing_mode || "master_stitch";
            if (bgmDbInp) bgmDbInp.value = String(Number.isFinite(Number(st.bgm_volume_db)) ? Number(st.bgm_volume_db) : -14);
            if (st.master_video_info) showMasterVideo(st.master_video_info);
            const rpChoices = EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks || ["Follow [13]", "None"];
            const audioChoices = EZ_MULTI_PROMPT_RUNNER_STATE.cachedAudioLoops || ["Follow [12]", "None"];
            if (globalBgmSel) {
                globalBgmSel.innerHTML = "";
                const curGlobalBgm = st.global_bgm_loop || "Follow [12]";
                const gAudioList = audioChoices.includes(curGlobalBgm) ? audioChoices : [...audioChoices, curGlobalBgm].filter(Boolean);
                gAudioList.forEach(af => {
                    const o = document.createElement("option");
                    o.value = af; o.textContent = af;
                    if (af === curGlobalBgm) o.selected = true;
                    globalBgmSel.appendChild(o);
                });
            }
            const sceneBgmChoices = ["Follow Global", ...audioChoices.filter(x => x && x !== "Follow Global")];
            if (heroRpSel) {
                heroRpSel.innerHTML = "";
                const heroList = rpChoices.includes(st.hero_character_refpack) ? rpChoices : [...rpChoices, st.hero_character_refpack].filter(Boolean);
                heroList.forEach(rp => {
                    const o = document.createElement("option");
                    o.value = rp; o.textContent = rp;
                    if (rp === (st.hero_character_refpack || "Follow [13]")) o.selected = true;
                    heroRpSel.appendChild(o);
                });
            }
            const rpBChoices = ["None", ...rpChoices.filter(x => x && x !== "Follow [13]" && x !== "None")];
            const activeImgMeta = ezGetActiveImageModelInfo();
            const activeImgUpper = String((activeImgMeta && activeImgMeta.label) || "Image [03–04]").toUpperCase();
            const methodMetaMap = {
                start: { label: _mpBi("🎬 START (SCENE 01)", "🎬 START (SCEN 01)"), bg: "#0c4a6e", fg: "#7dd3fc", bd: "#0284c7" },
                seamless_i2v_direct: { label: _mpBi(`🔗 DIRECT I2V (0-JUMP · ${activeImgUpper} BYPASS)`, `🔗 DIREKT I2V (0-HOPP · ${activeImgUpper} BYPASS)`), bg: "#064e3b", fg: "#6ee7b7", bd: "#10b981" },
                seamless_frame_and_refpack: { label: _mpBi(`🎨 ${activeImgUpper} I2I (LAST FRAME + REDRAW)`, `🎨 ${activeImgUpper} I2I (SISTA RUTA + OMRITNING)`), bg: "#2e1065", fg: "#d8b4fe", bd: "#8b5cf6" },
                hard_cut_refpack_only: { label: _mpBi("✂️ HARD CUT + SLOT-1 CHARACTER LOCK", "✂️ HARD CUT + SLOT-1 KARAKTÄRSLÅS"), bg: "#451a03", fg: "#fcd34d", bd: "#f59e0b" },
                standalone: { label: _mpBi("🧩 STANDALONE", "🧩 FRISTÅENDE"), bg: "#1e293b", fg: "#cbd5e1", bd: "#475569" },
            };
            const rolePillLabels = [
                ["character", "Char"],
                ["outfit", "Outfit"],
                ["location", "Loc"],
                ["item", "Item"],
                ["style", "Style"],
                ["voice", "Voice"],
            ];
            const sharedOpts = { rpChoices, rpBChoices, audioChoices, sceneBgmChoices, methodMetaMap, rolePillLabels };

            const prevInlineScroll = cardsBox.scrollTop;
            cardsBox.innerHTML = "";
            (st.scenes || []).forEach((sc, idx) => {
                cardsBox.appendChild(buildSceneCardElement(st, sc, idx, Object.assign({}, sharedOpts, { isModal: false })));
            });
            cardsBox.scrollTop = prevInlineScroll;

            if (studioModalCtx) {
                renderStudioModalContent(st, sharedOpts);
            }
            updateHeaderLocaleAndBadge();
        };

        const openEzMpStudioModal = () => {
            if (studioModalCtx && studioModalCtx.overlay && document.body.contains(studioModalCtx.overlay)) {
                renderCards();
                return;
            }
            if (!EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded) {
                ezFetchSequencerRefpacks().then(() => renderCards());
            }
            if (!EZ_MULTI_PROMPT_RUNNER_STATE.audioLoopsLoaded) {
                ezFetchSequencerAudioLoops().then(() => renderCards());
            }

            let isFullscreen = false;
            const ov = document.createElement("div");
            ov.className = "ez-mp-studio-modal-overlay";
            ov.style.cssText = "position:fixed;inset:0;background:rgba(4,6,14,0.90);backdrop-filter:blur(6px);z-index:100000;display:flex;align-items:center;justify-content:center;padding:10px;box-sizing:border-box;font-family:monospace;color:#f8fafc;overscroll-behavior:contain;";

            const shell = document.createElement("div");
            shell.className = "ez-mp-studio-modal-shell";
            shell.style.cssText = "width:97vw;height:95vh;max-width:1960px;background:#070a12;border:1.5px solid #38bdf8;border-radius:10px;box-shadow:0 24px 64px rgba(0,0,0,0.85);display:flex;flex-direction:column;overflow:hidden;box-sizing:border-box;overscroll-behavior:contain;";
            shell.innerHTML = `
              <div class="ez-mp-m-header" style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;background:linear-gradient(90deg,#0b1326,#131e3a);border-bottom:1px solid #1e293b;padding:12px 16px;">
                <span style="font-size:16px;font-weight:bold;color:#bae6fd;letter-spacing:0.35px;">📋 EZ CINEMATRIX — SCENE SEQUENCER STUDIO</span>
                <span class="ez-mp-m-badge" style="background:#064e3b;color:#34d399;border:1px solid #10b981;border-radius:5px;padding:3px 10px;font-size:12px;font-weight:bold;">0 SCENES</span>
                <span class="ez-mp-m-audiobadge" style="background:#042f2e;color:#99f6e4;border:1px solid #14b8a6;border-radius:5px;padding:3px 10px;font-size:12px;font-weight:bold;">🎧 LIVE [12] SCORE</span>
                <div style="margin-left:auto;display:flex;align-items:center;gap:7px;flex-wrap:wrap;">
                  <button type="button" class="ez-mp-m-add" style="background:#065f46;color:#d1fae5;border:1px solid #10b981;border-radius:5px;padding:6px 12px;font-size:12.5px;font-weight:bold;cursor:pointer;">+ Add Scene</button>
                  <button type="button" class="ez-mp-m-vibe" style="background:linear-gradient(90deg,#7e22ce,#c026d3);color:#fff;border:1px solid #f0abfc;border-radius:5px;padding:6px 12px;font-size:12.5px;font-weight:bold;cursor:pointer;">✨ Vibe Script</button>
                  <button type="button" class="ez-mp-m-paste" style="background:#1e1b4b;color:#c7d2fe;border:1px solid #6366f1;border-radius:5px;padding:6px 12px;font-size:12.5px;font-weight:bold;cursor:pointer;">📋 Paste Script</button>
                  <button type="button" class="ez-mp-m-from02" style="background:#172554;color:#93c5fd;border:1px solid #3b82f6;border-radius:5px;padding:6px 11px;font-size:12px;font-weight:bold;cursor:pointer;">📥 From [02]</button>
                  <button type="button" class="ez-mp-m-import" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:5px;padding:6px 11px;font-size:12px;cursor:pointer;">📂 Import</button>
                  <button type="button" class="ez-mp-m-export" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:5px;padding:6px 11px;font-size:12px;cursor:pointer;">💾 Export</button>
                  <button type="button" class="ez-mp-m-expandall" title="${_mpBi("Expand or collapse RefPack/Roles/Audio on all scenes", "Expandera eller fäll ihop RefPack/Roller/Ljud på alla scener")}" style="background:#1e293b;color:#bae6fd;border:1px solid #38bdf8;border-radius:5px;padding:6px 11px;font-size:12px;cursor:pointer;">${_mpBi("⚙ Show/Hide All", "⚙ Visa/Dölj alla")}</button>
                  <button type="button" class="ez-mp-m-max" style="background:#334155;color:#f8fafc;border:1px solid #475569;border-radius:5px;padding:6px 12px;font-size:12px;font-weight:bold;cursor:pointer;">⛶ Fullscreen</button>
                  <button type="button" class="ez-mp-m-close" style="background:#dc2626;color:#fff;border:none;border-radius:5px;padding:6px 14px;font-size:12.5px;font-weight:bold;cursor:pointer;">${_mpBi("✕ Close", "✕ Stäng")}</button>
                </div>
              </div>
              <div style="flex:1;min-height:0;display:grid;grid-template-columns:395px minmax(0,1fr);gap:0;overflow:hidden;">
                <div class="ez-mp-m-sidebar" style="background:#090e1a;border-right:1px solid #1e293b;padding:12px;display:flex;flex-direction:column;gap:11px;overflow-y:auto;overflow-x:hidden;min-height:0;box-sizing:border-box;overscroll-behavior:contain;">
                  <div style="display:flex;flex-direction:column;gap:6px;background:#0c1324;border:1px solid #1e293b;border-radius:7px;padding:10px;">
                    <div style="font-size:12px;font-weight:bold;color:#7dd3fc;">${_mpBi("🗂️ SCENE OVERVIEW (CLICK TO JUMP)", "🗂️ SCENÖVERSIKT (KLICKA FÖR ATT HOPPA)")}</div>
                    <div class="ez-mp-m-navlist" style="display:flex;flex-direction:column;gap:5px;max-height:220px;overflow-y:auto;overscroll-behavior:contain;"></div>
                  </div>
                  <div style="display:flex;flex-direction:column;gap:7px;background:#071a18;border:1px solid #0d9488;border-radius:7px;padding:10px;">
                    <div style="font-size:12px;font-weight:bold;color:#5eead4;">${_mpBi("🎵 SUNO / AUDIO & LIP-SYNC ([12])", "🎵 SUNO / LJUD & LIP-SYNC ([12])")}</div>
                    <select class="ez-mp-m-bgmmode" style="width:100%;min-width:0;box-sizing:border-box;background:#04100f;color:#ccfbf1;border:1px solid #14b8a6;border-radius:5px;padding:6px 8px;font-size:12px;font-weight:bold;">
                      <option value="master_stitch">${_mpBi("🎼 Master Score Post-Stitch (Recommended · Dialogue)", "🎼 Master Score Post-Stitch (Rekommenderad · Dialog)")}</option>
                      <option value="live_ez12_per_scene">${_mpBi("🎧 Live [12] during generation (Suno / Lip-Sync)", "🎧 Live [12] genom genereringen (Suno / Lip-Sync)")}</option>
                    </select>
                    <div style="display:flex;align-items:center;gap:6px;">
                      <select class="ez-mp-m-globalbgm" style="flex:1;min-width:0;background:#04100f;color:#e2e8f0;border:1px solid #0f766e;border-radius:5px;padding:6px 7px;font-size:12px;"></select>
                      <input type="number" class="ez-mp-m-bgmdb" min="-48" max="0" step="1" value="-14" style="width:54px;background:#04100f;color:#5eead4;border:1px solid #14b8a6;border-radius:5px;padding:6px 4px;font-size:12px;text-align:center;" />
                      <span style="font-size:11.5px;color:#99f6e4;">dB</span>
                      <button type="button" class="ez-mp-m-bgmref" style="background:#0f766e;color:#ccfbf1;border:1px solid #14b8a6;border-radius:5px;padding:5px 9px;font-size:12px;cursor:pointer;">🔄</button>
                    </div>
                    <div class="ez-mp-m-audiopill" style="font-size:11.5px;padding:6px 8px;border-radius:5px;background:#042f2e;border:1px solid #14b8a6;color:#99f6e4;line-height:1.45;"></div>
                  </div>
                  <div style="display:flex;flex-direction:column;gap:7px;background:#0c1424;border:1px solid #1d4ed8;border-radius:7px;padding:10px;">
                    <div style="font-size:12px;font-weight:bold;color:#93c5fd;">${_mpBi("🧬 HERO PACK A & CHARACTER LOCK", "🧬 HERO PACK A & KARAKTÄRSLÅS")}</div>
                    <div style="display:flex;gap:6px;">
                      <select class="ez-mp-m-herorp" style="flex:1;min-width:0;background:#06080f;color:#e0f2fe;border:1px solid #3b82f6;border-radius:5px;padding:6px 7px;font-size:12px;"></select>
                      <button type="button" class="ez-mp-m-buildhero" style="background:#1d4ed8;color:#eff6ff;border:1px solid #60a5fa;border-radius:5px;padding:6px 10px;font-size:11.5px;font-weight:bold;cursor:pointer;">🧬 Build</button>
                    </div>
                    <div style="display:flex;gap:6px;">
                      <button type="button" class="ez-mp-m-vlmcap" style="flex:1;background:#0c2340;color:#7dd3fc;border:1px solid #0284c7;border-radius:5px;padding:5px 7px;font-size:11px;font-weight:bold;cursor:pointer;" title="${_mpBi("Run VLM on Slot 1 to lock hair length, eyes, accessories, art style & full-body outfit across all scenes", "Kör VLM på Slot 1 för att låsa hårlängd, ögon, accessoarer, stil & helkroppskläder över alla scener")}">${_mpBi("🔍 VLM Caption", "🔍 VLM Caption")}</button>
                      <button type="button" class="ez-mp-m-sheetpack" style="flex:1;background:#3b0764;color:#e9d5ff;border:1px solid #a855f7;border-radius:5px;padding:5px 7px;font-size:11px;font-weight:bold;cursor:pointer;" title="${_mpBi("Generate 3 full-body views from Slot 1, bake Multi-Slot Hero RefPack (character + outfit) & optionally export LoRA dataset", "Generera 3 helkroppsvyer från Slot 1, baka Multi-Slot Hero RefPack (character + outfit) & valfri LoRA-export")}">${_mpBi("🧬 Full-Body Sheet → Pack", "🧬 Helkropps-Sheet → Pack")}</button>
                    </div>
                    <div class="ez-mp-m-closeupwarn" style="display:none;font-size:10.5px;padding:6px 8px;border-radius:5px;background:#3f1d0b;border:1px solid #f59e0b;color:#fde68a;line-height:1.4;"></div>
                    <label style="display:flex;align-items:center;gap:7px;font-size:11.5px;color:#cbd5e1;cursor:pointer;"><input type="checkbox" class="ez-mp-m-lockslot1" checked style="width:15px;height:15px;" /><span>${_mpBi("🔒 Slot-1 Character Chain ➔ Slot 2", "🔒 Slot-1 Karaktärskedja ➔ Slot 2")}</span></label>
                    <label style="display:flex;align-items:center;gap:7px;font-size:11.5px;color:#6ee7b7;cursor:pointer;"><input type="checkbox" class="ez-mp-m-s1direct" style="width:15px;height:15px;" /><span>${_mpBi("🔗 Scene 01 Direct I2V (0% redraw)", "🔗 Scen 01 Direkt I2V (0% omritning)")}</span></label>
                    <div class="ez-mp-m-contsummary" style="font-size:11px;padding:6px 8px;border-radius:5px;background:#0c182f;border:1px solid #3b82f6;color:#bfdbfe;line-height:1.45;"></div>
                    <div class="ez-mp-m-slotwarn" style="display:none;font-size:11px;padding:6px 8px;border-radius:5px;line-height:1.45;"></div>
                  </div>
                  <div style="display:flex;flex-direction:column;gap:7px;background:#0c1324;border:1px solid #1e293b;border-radius:7px;padding:10px;min-width:0;box-sizing:border-box;">
                    <div style="font-size:12px;font-weight:bold;color:#94a3b8;">${_mpBi("⚙️ PROJECT & PIPELINE", "⚙️ PROJEKT & PIPELINE")}</div>
                    <div style="display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:7px;min-width:0;">
                      <label style="display:flex;flex-direction:column;gap:3px;font-size:11px;color:#94a3b8;min-width:0;">Project ID<input type="text" class="ez-mp-m-pid" style="width:100%;min-width:0;box-sizing:border-box;background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:5px;padding:6px 7px;font-size:12px;font-family:monospace;" /></label>
                      <label style="display:flex;flex-direction:column;gap:3px;font-size:11px;color:#94a3b8;min-width:0;">Mode
                        <select class="ez-mp-m-mode" style="width:100%;min-width:0;box-sizing:border-box;background:#06080f;color:#38bdf8;border:1px solid #334155;border-radius:5px;padding:6px 7px;font-size:12px;font-weight:bold;">
                          <option value="image_batch">🖼️ Image Batch</option>
                          <option value="video_movie">🎬 Long-Film Video</option>
                        </select>
                      </label>
                      <label style="display:flex;flex-direction:column;gap:3px;font-size:11px;color:#94a3b8;min-width:0;">VLM Speed ([02])
                        <select class="ez-mp-m-vlm" style="width:100%;min-width:0;box-sizing:border-box;background:#06080f;color:#38bdf8;border:1px solid #334155;border-radius:5px;padding:6px 7px;font-size:11.5px;">
                          <option value="auto">⚡ Auto</option>
                          <option value="compact_image_only">🖼️ Compact (~220t)</option>
                          <option value="direct_bypass">🚀 Direct Bypass</option>
                          <option value="full_timeline">🎬 Full Timeline</option>
                        </select>
                      </label>
                      <label style="display:flex;flex-direction:column;gap:3px;font-size:11px;color:#94a3b8;min-width:0;">Seed / Stitch
                        <select class="ez-mp-m-seed" style="width:100%;min-width:0;box-sizing:border-box;background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:5px;padding:6px 7px;font-size:11.5px;">
                          <option value="increment">Increment (+1)</option>
                          <option value="random">Random / Scene</option>
                          <option value="fixed">Fixed Seed</option>
                        </select>
                      </label>
                    </div>
                    <select class="ez-mp-m-stitch" style="width:100%;min-width:0;box-sizing:border-box;background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:5px;padding:6px 7px;font-size:12px;">
                      <option value="micro_audio_xfade">Stitch: 25ms Audio Xfade</option>
                      <option value="hard_cut">Stitch: Hard Cut (Exact)</option>
                      <option value="short_dissolve">Stitch: 0.25s Dissolve</option>
                    </select>
                    <select class="ez-mp-m-contstrat" style="width:100%;min-width:0;box-sizing:border-box;background:#06080f;color:#6ee7b7;border:1px solid #059669;border-radius:5px;padding:6px 7px;font-size:11.5px;font-weight:bold;">
                      <option value="auto_location">${_mpBi("🎯 Auto (Direct I2V same location · Hard Cut new location)", "🎯 Auto (Direkt I2V samma miljö · Hard Cut ny miljö)")}</option>
                      <option value="always_direct_i2v">${_mpBi("🔗 Always Direct I2V (0-Jump)", "🔗 Alltid Direkt I2V (0-Hopp)")}</option>
                      <option value="always_krea2_i2i">${_mpBi("🎨 Always Image I2I", "🎨 Alltid Bild-I2I")}</option>
                    </select>
                    <div style="display:flex;flex-direction:column;gap:4px;">
                      <div style="font-size:11.5px;color:#c4b5fd;font-weight:bold;">${ezTr("mp.hg_label", "⚡ Hourglass & EZ [17] Quality / Speed")}</div>
                      <select class="ez-mp-m-hgmode" style="width:100%;min-width:0;box-sizing:border-box;background:#06080f;color:#ddd6fe;border:1px solid #7c3aed;border-radius:5px;padding:6px 7px;font-size:11.5px;font-weight:bold;">
                        <option value="auto_smart">${ezTr("mp.hg_opt_auto_smart", "✨ Auto (Smart — Full-Res Tail + Safe EZ [17])")}</option>
                        <option value="native_quality">${ezTr("mp.hg_opt_native_quality", "💎 Max Quality (Hourglass Off · 100% Native)")}</option>
                        <option value="balanced_turbo">${ezTr("mp.hg_opt_balanced_turbo", "⚡ Balanced Turbo (Full-Res Final 25% + Face Lock)")}</option>
                        <option value="fast_draft">${ezTr("mp.hg_opt_fast_draft", "🚀 Fast Draft (EZ [17] Turbo Preview)")}</option>
                        <option value="manual_nodes">${ezTr("mp.hg_opt_manual_nodes", "🎛️ Manual (Follow [07] & [17] Nodes)")}</option>
                      </select>
                      <div class="ez-mp-m-hgdesc" style="font-size:11px;color:#c4b5fd;line-height:1.45;padding:6px 8px;border-radius:5px;background:#0e0b22;border:1px solid #4c1d95;"></div>
                    </div>
                    <label style="display:flex;align-items:center;gap:7px;font-size:11.5px;color:#fde68a;cursor:pointer;"><input type="checkbox" class="ez-mp-m-autoshot" checked style="width:15px;height:15px;" /><span>${_mpBi("⏱️ Auto-Shots (preserves text)", "⏱️ Auto-Shots (bevarar text)")}</span></label>
                  </div>
                  <div style="display:flex;flex-direction:column;gap:7px;margin-top:auto;padding-top:6px;border-top:1px solid #1e293b;">
                    <div style="display:flex;gap:7px;">
                      <button type="button" class="ez-mp-m-run" style="flex:1;background:linear-gradient(90deg,#0284c7,#7c3aed);color:#fff;border:none;border-radius:6px;padding:10px 12px;font-size:13px;font-weight:bold;cursor:pointer;">▶ Run Sequence</button>
                      <button type="button" class="ez-mp-m-stop" style="display:none;flex:1;background:#b91c1c;color:#fff;border:none;border-radius:6px;padding:10px 12px;font-size:13px;font-weight:bold;cursor:pointer;">⏹ Stop</button>
                      <button type="button" class="ez-mp-m-stitchbtn" style="background:#0f766e;color:#ccfbf1;border:1px solid #14b8a6;border-radius:6px;padding:10px 12px;font-size:12.5px;font-weight:bold;cursor:pointer;">🎬 Stitch</button>
                    </div>
                    <div class="ez-mp-m-status" style="font-size:12px;color:#7dd3fc;min-height:18px;line-height:1.45;"></div>
                    <div class="ez-mp-m-masterbox" style="display:none;flex-direction:column;gap:5px;background:#052e16;border:1px solid #22c55e;border-radius:6px;padding:8px;">
                      <div style="display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#86efac;font-weight:bold;">
                        <span class="ez-mp-m-masterlbl">🎬 MASTER READY</span>
                        <a class="ez-mp-m-masterlink" target="_blank" style="color:#38bdf8;text-decoration:underline;font-size:11.5px;">⬇ OPEN MP4</a>
                      </div>
                      <video class="ez-mp-m-mastervid" controls playsinline style="width:100%;max-height:220px;background:#000;border-radius:4px;"></video>
                    </div>
                  </div>
                </div>
                <div class="ez-mp-m-main" style="display:flex;flex-direction:column;gap:12px;padding:14px 18px;overflow-y:auto;min-height:0;background:#060911;overscroll-behavior:contain;">
                  <div class="ez-mp-m-vibedrawer" style="display:none;flex-direction:column;gap:8px;background:#160c24;border:1px solid #a855f7;border-radius:7px;padding:12px;">
                    <div style="font-size:13px;color:#e9d5ff;"><b>✨ ALLAN BALLAN VIBE-TO-MOVIE BUILDER</b> — ${_mpBi("Write your idea and scene cards will be generated automatically.", "Skriv din idé så byggs scenerna automatiskt.")}</div>
                    <textarea class="ez-mp-m-vibeta" rows="3" placeholder="${_mpBi("e.g. sad girl in a futuristic city walking home in neon rain...", "t.ex. sad girl in a futuristic city walking home in neon rain...")}" style="width:100%;box-sizing:border-box;background:#080512;color:#f3e8ff;border:1px solid #7e22ce;border-radius:5px;padding:10px;font-family:monospace;font-size:13.5px;line-height:1.5;resize:vertical;overscroll-behavior:contain;"></textarea>
                    <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                      <button type="button" class="ez-mp-m-vibeapply" style="background:linear-gradient(90deg,#7e22ce,#c026d3);color:#fff;border:1px solid #f0abfc;border-radius:5px;padding:7px 16px;font-size:12.5px;font-weight:bold;cursor:pointer;">${_mpBi("✨ Build Scene Cards", "✨ Bygg Scenkort")}</button>
                      <button type="button" class="ez-mp-m-vibecancel" style="background:#1e293b;color:#cbd5e1;border:1px solid #334155;border-radius:5px;padding:7px 14px;font-size:12.5px;cursor:pointer;">${_mpBi("Close", "Stäng")}</button>
                    </div>
                  </div>
                  <div class="ez-mp-m-pastedrawer" style="display:none;flex-direction:column;gap:8px;background:#0d1321;border:1px solid #4f46e5;border-radius:7px;padding:12px;">
                    <div style="font-size:13px;color:#a5b4fc;">${_mpBi("Paste script (<b>Scene 1:</b> + <b>[Shot 1]..[Shot 4]</b>, <b>---</b> or numbered list)", "Klistra in manus (<b>Scene 1:</b> + <b>[Shot 1]..[Shot 4]</b>, <b>---</b> eller numrerad lista)")}</div>
                    <textarea class="ez-mp-m-pasteta" rows="8" placeholder="Scene 1:\nOpening setting...\n[Shot 1]\nAction & dialogue..." style="width:100%;box-sizing:border-box;background:#06080f;color:#e2e8f0;border:1px solid #334155;border-radius:5px;padding:10px;font-family:monospace;font-size:13.5px;line-height:1.5;resize:vertical;overscroll-behavior:contain;"></textarea>
                    <div style="display:flex;gap:8px;">
                      <button type="button" class="ez-mp-m-pasteapply" style="background:#4f46e5;color:#fff;border:none;border-radius:5px;padding:7px 16px;font-size:12.5px;font-weight:bold;cursor:pointer;">⚡ Split into Scene Cards</button>
                      <button type="button" class="ez-mp-m-pastecancel" style="background:#1e293b;color:#94a3b8;border:1px solid #334155;border-radius:5px;padding:7px 14px;font-size:12.5px;cursor:pointer;">${_mpBi("Close", "Stäng")}</button>
                    </div>
                  </div>
                  <div class="ez-mp-m-charbank"></div>
                  <div class="ez-mp-m-cards" style="display:flex;flex-direction:column;gap:14px;"></div>
                </div>
              </div>
            `;
            ov.appendChild(shell);
            document.body.appendChild(ov);

            const mSidebarEl = shell.querySelector(".ez-mp-m-sidebar");
            const mMainEl = shell.querySelector(".ez-mp-m-main");

            // Hard-lock mouse-wheel scrolling to the foreground Studio panes so ComfyUI's LiteGraph canvas
            // NEVER zooms or scrolls in the background (even over backdrop, header, or at scroll boundaries).
            const onStudioModalWheel = (ev) => {
                if (!studioModalCtx || !ov.parentNode || (document.body && typeof document.body.contains === "function" && !document.body.contains(ov))) {
                    closeStudioModal();
                    return;
                }
                if (typeof document !== "undefined" && (document.getElementById("ez-mp-thumb-picker-modal") || document.getElementById("ez-mp-image-lightbox"))) {
                    return;
                }
                if (ev._ezStudioWheelHandled) return;
                ev._ezStudioWheelHandled = true;
                if (typeof ev.stopImmediatePropagation === "function") ev.stopImmediatePropagation();
                if (typeof ev.stopPropagation === "function") ev.stopPropagation();
                if (ev.cancelable !== false && typeof ev.preventDefault === "function") ev.preventDefault();

                let dy = Number(ev.deltaY || 0);
                if (!dy && ev.wheelDelta) dy = -Number(ev.wheelDelta);
                if (!dy) return;
                if (ev.deltaMode === 1) dy *= 32;
                else if (ev.deltaMode === 2) dy *= 320;

                const canScrollInDir = (el, delta) => {
                    if (!el || typeof el.scrollHeight !== "number" || typeof el.clientHeight !== "number") return false;
                    if (el.scrollHeight <= el.clientHeight + 1) return false;
                    const maxTop = el.scrollHeight - el.clientHeight;
                    const curTop = Number(el.scrollTop || 0);
                    return delta > 0 ? (curTop < maxTop - 0.5) : (curTop > 0.5);
                };
                const isScrollableContainer = (el) => {
                    if (!el || typeof el.scrollHeight !== "number" || typeof el.clientHeight !== "number") return false;
                    if (el.scrollHeight <= el.clientHeight + 1) return false;
                    const tag = String(el.tagName || "").toUpperCase();
                    if (tag === "TEXTAREA" || tag === "SELECT") return true;
                    const cls = String(el.className || "");
                    if (cls.includes("ez-mp-m-sidebar") || cls.includes("ez-mp-m-main") || cls.includes("ez-mp-m-navlist")) return true;
                    if (typeof window !== "undefined" && typeof window.getComputedStyle === "function") {
                        try {
                            const ovY = String(window.getComputedStyle(el).overflowY || "").toLowerCase();
                            if (ovY === "auto" || ovY === "scroll" || ovY === "overlay") return true;
                        } catch (_e) {}
                    }
                    return false;
                };

                const target = ev.target;
                if (target === ov || ev.ctrlKey) return;
                const insideSidebar = Boolean(mSidebarEl && typeof mSidebarEl.contains === "function" && target && mSidebarEl.contains(target));
                const insideMain = Boolean(mMainEl && typeof mMainEl.contains === "function" && target && mMainEl.contains(target));
                let scrollTarget = null;
                let cur = target;
                while (cur && cur !== ov) {
                    if (isScrollableContainer(cur) && canScrollInDir(cur, dy)) {
                        scrollTarget = cur;
                        break;
                    }
                    if (cur === shell) break;
                    cur = cur.parentNode;
                }
                if (!scrollTarget) {
                    if (insideSidebar) {
                        if (mSidebarEl && canScrollInDir(mSidebarEl, dy)) scrollTarget = mSidebarEl;
                    } else if (insideMain) {
                        if (mMainEl && canScrollInDir(mMainEl, dy)) scrollTarget = mMainEl;
                    } else if (mMainEl && canScrollInDir(mMainEl, dy)) {
                        scrollTarget = mMainEl;
                    }
                }
                if (scrollTarget) {
                    const maxTop = Math.max(0, Number(scrollTarget.scrollHeight || 0) - Number(scrollTarget.clientHeight || 0));
                    const nextTop = Math.max(0, Math.min(maxTop, Number(scrollTarget.scrollTop || 0) + dy));
                    scrollTarget.scrollTop = nextTop;
                }
            };

            // Isolate ComfyUI LiteGraph from wheel/mousewheel/key/pointer/clipboard events inside modal
            const stopOnly = (ev) => { ev.stopPropagation(); };
            ["wheel", "mousewheel", "mousedown", "pointerdown", "mouseup", "keydown", "keyup", "contextmenu", "paste", "copy", "cut"].forEach(evName => {
                shell.addEventListener(evName, stopOnly, false);
            });
            ["wheel", "mousewheel"].forEach(wEv => {
                ov.addEventListener(wEv, onStudioModalWheel, { passive: false, capture: true });
                if (typeof window !== "undefined" && typeof window.addEventListener === "function") {
                    window.addEventListener(wEv, onStudioModalWheel, { passive: false, capture: true });
                } else if (document && typeof document.addEventListener === "function") {
                    document.addEventListener(wEv, onStudioModalWheel, { passive: false, capture: true });
                }
            });

            const closeStudioModal = () => {
                document.removeEventListener("keydown", onEscKey, true);
                ["wheel", "mousewheel"].forEach(wEv => {
                    ov.removeEventListener(wEv, onStudioModalWheel, true);
                    if (typeof window !== "undefined" && typeof window.removeEventListener === "function") {
                        window.removeEventListener(wEv, onStudioModalWheel, true);
                    } else if (document && typeof document.removeEventListener === "function") {
                        document.removeEventListener(wEv, onStudioModalWheel, true);
                    }
                });
                if (ov.parentNode) ov.parentNode.removeChild(ov);
                studioModalCtx = null;
                renderCards();
            };
            const onEscKey = (ev) => {
                if (ev.key === "Escape") {
                    ev.preventDefault();
                    ev.stopPropagation();
                    closeStudioModal();
                }
            };
            document.addEventListener("keydown", onEscKey, true);
            ov.addEventListener("mousedown", (ev) => {
                if (ev.target === ov) closeStudioModal();
            });

            studioModalCtx = {
                overlay: ov,
                shell,
                badgeSpan: shell.querySelector(".ez-mp-m-badge"),
                audioBadgeSpan: shell.querySelector(".ez-mp-m-audiobadge"),
                navList: shell.querySelector(".ez-mp-m-navlist"),
                charBankBox: shell.querySelector(".ez-mp-m-charbank"),
                cardsBox: shell.querySelector(".ez-mp-m-cards"),
                modeSel: shell.querySelector(".ez-mp-m-mode"),
                pidInp: shell.querySelector(".ez-mp-m-pid"),
                vlmSel: shell.querySelector(".ez-mp-m-vlm"),
                seedSel: shell.querySelector(".ez-mp-m-seed"),
                stitchSel: shell.querySelector(".ez-mp-m-stitch"),
                contStratSel: shell.querySelector(".ez-mp-m-contstrat"),
                hgModeSel: shell.querySelector(".ez-mp-m-hgmode"),
                hgModeDesc: shell.querySelector(".ez-mp-m-hgdesc"),
                autoShotSyncChk: shell.querySelector(".ez-mp-m-autoshot"),
                heroRpSel: shell.querySelector(".ez-mp-m-herorp"),
                lockSlot1Chk: shell.querySelector(".ez-mp-m-lockslot1"),
                s1DirectI2VChk: shell.querySelector(".ez-mp-m-s1direct"),
                slotMismatchWarn: shell.querySelector(".ez-mp-m-slotwarn"),
                continuitySummaryEl: shell.querySelector(".ez-mp-m-contsummary"),
                bgmModeSel: shell.querySelector(".ez-mp-m-bgmmode"),
                bgmDbInp: shell.querySelector(".ez-mp-m-bgmdb"),
                globalBgmSel: shell.querySelector(".ez-mp-m-globalbgm"),
                audioLivePill: shell.querySelector(".ez-mp-m-audiopill"),
                runBtn: shell.querySelector(".ez-mp-m-run"),
                stopBtn: shell.querySelector(".ez-mp-m-stop"),
                statusEl: shell.querySelector(".ez-mp-m-status"),
                masterBox: shell.querySelector(".ez-mp-m-masterbox"),
                masterLbl: shell.querySelector(".ez-mp-m-masterlbl"),
                masterLink: shell.querySelector(".ez-mp-m-masterlink"),
                masterVid: shell.querySelector(".ez-mp-m-mastervid"),
            };

            const mMaxBtn = shell.querySelector(".ez-mp-m-max");
            mMaxBtn.onclick = () => {
                isFullscreen = !isFullscreen;
                ov.style.padding = isFullscreen ? "0px" : "10px";
                shell.style.width = isFullscreen ? "100vw" : "97vw";
                shell.style.height = isFullscreen ? "100vh" : "95vh";
                shell.style.maxWidth = isFullscreen ? "none" : "1960px";
                shell.style.borderRadius = isFullscreen ? "0px" : "10px";
                mMaxBtn.textContent = isFullscreen ? "🗗 Restore" : "⛶ Fullscreen";
            };
            shell.querySelector(".ez-mp-m-close").onclick = closeStudioModal;
            shell.querySelector(".ez-mp-m-add").onclick = () => addBtn.onclick();
            shell.querySelector(".ez-mp-m-from02").onclick = () => from02Btn && from02Btn.onclick();
            shell.querySelector(".ez-mp-m-import").onclick = () => importBtn.onclick();
            shell.querySelector(".ez-mp-m-export").onclick = () => exportBtn.onclick();
            shell.querySelector(".ez-mp-m-buildhero").onclick = () => buildHeroBtn && buildHeroBtn.onclick();
            const mVlmCapBtn = shell.querySelector(".ez-mp-m-vlmcap");
            if (mVlmCapBtn) {
                mVlmCapBtn.onclick = async () => {
                    mVlmCapBtn.disabled = true;
                    try {
                        await ezRunVlmCharacterCaption(node._ezMpState || makeDefaultState(), "char_1");
                    } finally {
                        mVlmCapBtn.disabled = false;
                    }
                };
            }
            const mSheetPackBtn = shell.querySelector(".ez-mp-m-sheetpack");
            if (mSheetPackBtn) {
                mSheetPackBtn.onclick = () => {
                    ezOpenFullBodyCharacterSheetModal(node._ezMpState || makeDefaultState(), "char_1");
                };
            }
            shell.querySelector(".ez-mp-m-bgmref").onclick = () => bgmRefreshBtn && bgmRefreshBtn.onclick();
            shell.querySelector(".ez-mp-m-run").onclick = () => runBtn.onclick();
            shell.querySelector(".ez-mp-m-stop").onclick = () => stopBtn.onclick();
            shell.querySelector(".ez-mp-m-stitchbtn").onclick = () => stitchBtn.onclick();
            shell.querySelector(".ez-mp-m-expandall").onclick = () => {
                const st = node._ezMpState || makeDefaultState();
                const anyCollapsed = (st.scenes || []).some(s => s && !s.meta_expanded);
                (st.scenes || []).forEach(s => { if (s) s.meta_expanded = anyCollapsed; });
                persistState(st);
                renderCards();
            };

            const mVibeDrawer = shell.querySelector(".ez-mp-m-vibedrawer");
            const mVibeTa = shell.querySelector(".ez-mp-m-vibeta");
            const mPasteDrawer = shell.querySelector(".ez-mp-m-pastedrawer");
            const mPasteTa = shell.querySelector(".ez-mp-m-pasteta");
            shell.querySelector(".ez-mp-m-vibe").onclick = () => {
                const open = mVibeDrawer.style.display !== "none";
                mVibeDrawer.style.display = open ? "none" : "flex";
                if (!open) {
                    mPasteDrawer.style.display = "none";
                    if (!mVibeTa.value && vibeTa && vibeTa.value) mVibeTa.value = vibeTa.value;
                    mVibeTa.focus();
                }
            };
            shell.querySelector(".ez-mp-m-vibecancel").onclick = () => { mVibeDrawer.style.display = "none"; };
            shell.querySelector(".ez-mp-m-vibeapply").onclick = async () => {
                if (vibeTa) vibeTa.value = mVibeTa.value;
                if (vibeApply && vibeApply.onclick) await vibeApply.onclick();
                mVibeDrawer.style.display = "none";
            };
            shell.querySelector(".ez-mp-m-paste").onclick = () => {
                const open = mPasteDrawer.style.display !== "none";
                mPasteDrawer.style.display = open ? "none" : "flex";
                if (!open) {
                    mVibeDrawer.style.display = "none";
                    mPasteTa.focus();
                }
            };
            shell.querySelector(".ez-mp-m-pastecancel").onclick = () => { mPasteDrawer.style.display = "none"; };
            shell.querySelector(".ez-mp-m-pasteapply").onclick = () => {
                try {
                    if (pasteTa) pasteTa.value = mPasteTa.value;
                    const applied = (pasteApply && typeof pasteApply.onclick === "function") ? pasteApply.onclick() : false;
                    if (applied !== false) {
                        mPasteDrawer.style.display = "none";
                    }
                } catch (err) {
                    console.error("[EZ Sequencer Studio] Paste split error:", err);
                    setStatus(_mpBi(`⚠️ Paste split error: ${err.message || err}`, `⚠️ Fel vid uppdelning av manus: ${err.message || err}`), "#f87171");
                }
            };

            studioModalCtx.modeSel.onchange = () => { modeSel.value = studioModalCtx.modeSel.value; modeSel.onchange(); };
            studioModalCtx.pidInp.onchange = () => {
                pidInp.value = studioModalCtx.pidInp.value;
                pidInp.onchange();
                ezFetchCharacterBank(node._ezMpState);
            };
            ezFetchCharacterBank(node._ezMpState);
            studioModalCtx.vlmSel.onchange = () => { if (vlmSel) { vlmSel.value = studioModalCtx.vlmSel.value; vlmSel.onchange(); } };
            studioModalCtx.seedSel.onchange = () => { seedSel.value = studioModalCtx.seedSel.value; seedSel.onchange(); };
            studioModalCtx.stitchSel.onchange = () => { stitchSel.value = studioModalCtx.stitchSel.value; stitchSel.onchange(); };
            studioModalCtx.contStratSel.onchange = () => { if (contStratSel) { contStratSel.value = studioModalCtx.contStratSel.value; contStratSel.onchange(); } };
            if (studioModalCtx.hgModeSel) studioModalCtx.hgModeSel.onchange = () => { if (hgModeSel) { hgModeSel.value = studioModalCtx.hgModeSel.value; hgModeSel.onchange(); } };
            studioModalCtx.autoShotSyncChk.onchange = () => { if (autoShotSyncChk) { autoShotSyncChk.checked = studioModalCtx.autoShotSyncChk.checked; autoShotSyncChk.onchange(); } };
            studioModalCtx.heroRpSel.onchange = () => { if (heroRpSel) { heroRpSel.value = studioModalCtx.heroRpSel.value; heroRpSel.onchange(); } };
            studioModalCtx.lockSlot1Chk.onchange = () => { if (lockSlot1Chk) { lockSlot1Chk.checked = studioModalCtx.lockSlot1Chk.checked; lockSlot1Chk.onchange(); } };
            studioModalCtx.s1DirectI2VChk.onchange = () => { if (s1DirectI2VChk) { s1DirectI2VChk.checked = studioModalCtx.s1DirectI2VChk.checked; s1DirectI2VChk.onchange(); } };
            studioModalCtx.bgmModeSel.onchange = () => { if (bgmModeSel) { bgmModeSel.value = studioModalCtx.bgmModeSel.value; bgmModeSel.onchange(); } };
            studioModalCtx.bgmDbInp.onchange = () => { if (bgmDbInp) { bgmDbInp.value = studioModalCtx.bgmDbInp.value; bgmDbInp.onchange(); } };
            studioModalCtx.globalBgmSel.onchange = () => { if (globalBgmSel) { globalBgmSel.value = studioModalCtx.globalBgmSel.value; globalBgmSel.onchange(); } };

            try {
                renderCards();
            } catch (err) {
                console.error("[EZ Sequencer Studio] Initial renderCards error:", err);
                setStatus(_mpBi(`⚠️ Studio render error: ${err.message || err}`, `⚠️ Studio renderingsfel: ${err.message || err}`), "#f87171");
            }
        };

        if (popoutBtn) {
            popoutBtn.onclick = () => openEzMpStudioModal();
        }

        toggleBtn.onclick = () => {
            const open = bodyEl.style.display !== "none";
            bodyEl.style.display = open ? "none" : "flex";
            if (!open) {
                if (!EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded) {
                    ezFetchSequencerRefpacks().then(() => renderCards());
                }
                if (!EZ_MULTI_PROMPT_RUNNER_STATE.audioLoopsLoaded) {
                    ezFetchSequencerAudioLoops().then(() => renderCards());
                }
                renderCards();
            }
            if (app.graph) app.graph.setDirtyCanvas(true, true);
        };

        modeSel.onchange = () => {
            const st = node._ezMpState || makeDefaultState();
            st.mode = modeSel.value;
            if (st.mode === "video_movie" && Array.isArray(st.scenes) && st.scenes.length >= 2) {
                const allStandalone = st.scenes.every(s => !s || s.continuity_mode === "standalone");
                if (allStandalone) {
                    const strat = st.continuity_strategy || "auto_location";
                    st.scenes.forEach((s, idx) => {
                        if (!s) return;
                        if (idx === 0) s.continuity_mode = "start";
                        else if (strat === "always_direct_i2v") s.continuity_mode = "seamless_i2v_direct";
                        else if (strat === "always_krea2_i2i") s.continuity_mode = "seamless_frame_and_refpack";
                        else s.continuity_mode = "hard_cut_refpack_only";
                    });
                }
            }
            persistState(st);
            renderCards();
        };
        pidInp.onchange = () => {
            const st = node._ezMpState || makeDefaultState();
            const nextPid = pidInp.value.trim() || makeDefaultState().project_id;
            const changed = String(st.project_id || "") !== nextPid;
            st.project_id = nextPid;
            if (changed) {
                st.character_bank = {};
                st._charBankRev = Date.now();
            }
            persistState(st);
            if (changed) {
                renderCards();
                ezFetchCharacterBank(st);
            }
        };
        if (vlmSel) vlmSel.onchange = () => { node._ezMpState.vlm_compile_mode = vlmSel.value || "auto"; persistState(node._ezMpState); updateHeaderLocaleAndBadge(); };
        seedSel.onchange = () => { node._ezMpState.global_seed_step = seedSel.value; persistState(node._ezMpState); };
        stitchSel.onchange = () => { node._ezMpState.stitch_transition = stitchSel.value; persistState(node._ezMpState); };
        if (contStratSel) {
            contStratSel.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.continuity_strategy = contStratSel.value || "auto_location";
                if (st.mode === "video_movie" && Array.isArray(st.scenes) && st.scenes.length >= 2) {
                    if (st.continuity_strategy === "always_direct_i2v") {
                        st.scenes.forEach((s, idx) => { if (s && idx > 0) s.continuity_mode = "seamless_i2v_direct"; });
                    } else if (st.continuity_strategy === "always_krea2_i2i") {
                        st.scenes.forEach((s, idx) => { if (s && idx > 0) s.continuity_mode = "seamless_frame_and_refpack"; });
                    }
                }
                persistState(st);
                renderCards();
            };
        }
        if (autoShotSyncChk) {
            autoShotSyncChk.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.auto_shot_sync = Boolean(autoShotSyncChk.checked);
                persistState(st);
                setStatus(
                    st.auto_shot_sync
                        ? _mpBi("⏱️ Auto-Shots ON: changing scene duration pauses/restores shots non-destructively.", "⏱️ Auto-Shots PÅ: ändrad scentid pausar/återaktiverar shots icke-destruktivt.")
                        : _mpBi("⏱️ Auto-Shots OFF: all shots are sent regardless of scene duration.", "⏱️ Auto-Shots AV: alla shots skickas oavsett scenlängd."),
                    "#fde68a"
                );
            };
        }
        if (heroRpSel) {
            heroRpSel.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.hero_character_refpack = heroRpSel.value || "Follow [13]";
                persistState(st);
                renderCards();
            };
        }
        if (lockSlot1Chk) {
            lockSlot1Chk.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.lock_slot1_character_chain = Boolean(lockSlot1Chk.checked);
                persistState(st);
                renderCards();
            };
        }
        if (s1DirectI2VChk) {
            s1DirectI2VChk.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.s1_direct_i2v_manual_override = true;
                if (Array.isArray(st.scenes) && st.scenes.length > 0 && st.scenes[0]) {
                    st.scenes[0].continuity_mode = s1DirectI2VChk.checked ? "seamless_i2v_direct" : "start";
                    persistState(st);
                    renderCards();
                }
            };
        }
        if (hgModeSel) {
            hgModeSel.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.hourglass_pipeline_mode = hgModeSel.value || "auto_smart";
                persistState(st);
                renderCards();
                const hgInfo = ezDescribeHourglassPipelineMode(st.hourglass_pipeline_mode);
                setStatus(hgInfo.text, hgInfo.fg);
            };
        }
        if (bgmModeSel) {
            bgmModeSel.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.bgm_routing_mode = bgmModeSel.value || "master_stitch";
                st.bgm_routing_mode_explicit = true;
                persistState(st);
                updateHeaderLocaleAndBadge();
                renderCards();
            };
        }
        if (bgmDbInp) {
            bgmDbInp.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.bgm_volume_db = Math.max(-48, Math.min(0, parseFloat(bgmDbInp.value) || -14));
                persistState(st);
                updateHeaderLocaleAndBadge();
            };
        }
        if (globalBgmSel) {
            globalBgmSel.onchange = () => {
                const st = node._ezMpState || makeDefaultState();
                st.global_bgm_loop = globalBgmSel.value || "Follow [12]";
                persistState(st);
                renderCards();
            };
        }
        if (bgmRefreshBtn) {
            bgmRefreshBtn.onclick = async () => {
                await ezFetchSequencerAudioLoops();
                renderCards();
                const cnt = Math.max(0, (EZ_MULTI_PROMPT_RUNNER_STATE.cachedAudioLoops || []).length - 2);
                setStatus(_mpBi(`🔄 Scanned audio folders: ${cnt} ambient/music loop(s) found.`, `🔄 Skannade ljudmappar: ${cnt} ambient/musik-loop(ar) hittade.`), "#5eead4");
            };
        }
        if (buildHeroBtn) {
            buildHeroBtn.onclick = async () => {
                if (EZ_MULTI_PROMPT_RUNNER_STATE.running) {
                    setStatus(_mpBi("⚠️ Wait until the active scene finishes before building Pack A (Slot 1 is temporarily cleared during Hard Cuts).", "⚠️ Vänta tills den aktiva scenen är klar innan du bygger Pack A (Slot 1 töms tillfälligt under Hard Cut)."), "#fbbf24");
                    return;
                }
                const st = node._ezMpState || makeDefaultState();
                const heroImg = ezResolveSlot1HeroCharacterImage();
                if (!heroImg) {
                    setStatus(_mpBi("⚠️ Select your clean original character image in EZ [13] Slot 1 (or Slot 2 / [01] source_image) before building Pack A.", "⚠️ Välj först din egen originalbild i EZ [13] Slot 1 (eller Slot 2 / [01] source_image) innan du bygger Pack A."), "#fbbf24");
                    return;
                }
                const node05 = ezFindSiblingNodeByBaseType(node, "EZCinematrixVideoEngineAndLoraStack");
                const vaeName = node05 && Array.isArray(node05.widgets)
                    ? String((node05.widgets.find(w => w && w.name === "video_vae_name") || {}).value || "").trim()
                    : "";
                const packName = `${(st.project_id || "movie").replace(/[^a-zA-Z0-9_-]+/g, "_")}_hero_char`;
                buildHeroBtn.disabled = true;
                setStatus(_mpBi(`🧬 Encoding Hero Character RefPack A from ${heroImg} (${packName}.safetensors)...`, `🧬 Kodar Hero Character RefPack A från ${heroImg} (${packName}.safetensors)...`), "#38bdf8");
                try {
                    const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/build_hero_refpack", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            image_name: heroImg,
                            pack_name: packName,
                            vae_name: vaeName,
                            default_strength: 1.0,
                            default_copies: 2,
                            role: "character",
                        }),
                    });
                    const data = await resp.json();
                    if (resp.ok && data && data.status === "ok" && data.filename) {
                        if (Array.isArray(data.refpacks) && data.refpacks.length > 0) {
                            EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks = data.refpacks;
                            EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded = true;
                        }
                        st.hero_character_refpack = data.filename;
                        const node13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
                        if (node13 && Array.isArray(node13.widgets)) {
                            for (const wN of ["h3_refpack_file", "h3_refpack_b_file"]) {
                                const ww = node13.widgets.find(w => w && w.name === wN);
                                if (ww && ww.options && Array.isArray(ww.options.values) && !ww.options.values.includes(data.filename)) {
                                    ww.options.values.push(data.filename);
                                }
                            }
                            ezSetNodeWidgetValue(node13, "h3_refpack_file", data.filename);
                        }
                        persistState(st);
                        renderCards();
                        setStatus(_mpBi(`✅ Hero Pack A saved & locked for the entire chain: ${data.filename}`, `✅ Hero Pack A sparad & låst för hela kedjan: ${data.filename}`), "#4ade80");
                    } else {
                        setStatus(_mpBi(`⚠️ Could not build Pack A: ${(data && data.message) || "Unknown error"}`, `⚠️ Kunde inte bygga Pack A: ${(data && data.message) || "Okänt fel"}`), "#f87171");
                    }
                } catch (err) {
                    setStatus(_mpBi(`⚠️ Build Pack A error: ${err.message || err}`, `⚠️ Build Pack A fel: ${err.message || err}`), "#f87171");
                } finally {
                    buildHeroBtn.disabled = false;
                }
            };
        }

        const ezResolveActiveVlmSettingsFromNode02 = () => {
            const n02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
            let vlmModel = "";
            let lmEndpoint = "";
            if (n02 && Array.isArray(n02.widgets)) {
                const wMod = n02.widgets.find(w => w && (w.name === "vlm_model_name" || w.name === "model_name" || w.name === "qwen_model"));
                if (wMod && wMod.value) vlmModel = String(wMod.value).trim();
                const wEp = n02.widgets.find(w => w && (w.name === "lm_studio_endpoint" || w.name === "api_endpoint"));
                if (wEp && wEp.value) lmEndpoint = String(wEp.value).trim();
            }
            return { vlmModel, lmEndpoint };
        };

        const ezResolveSlot3OutfitImage = () => {
            const n13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
            if (n13 && Array.isArray(n13.widgets)) {
                for (const wName of ["slot3_clothing_image", "slot3_outfit_image", "slot_3_outfit_image", "outfit_image"]) {
                    const ww = n13.widgets.find(w => w && w.name === wName);
                    if (ww && ww.value && String(ww.value).trim() && !/^none$/i.test(String(ww.value).trim())) {
                        return String(ww.value).trim();
                    }
                }
            }
            return "";
        };

        const ezBuildClientFallbackCaptionFromScene1 = (stObj) => {
            const s1 = Array.isArray(stObj && stObj.scenes) && stObj.scenes[0]
                ? String(stObj.scenes[0].prompt || "").trim()
                : "";
            if (!s1) {
                return "consistent character matching Slot 1 anchor; outfit: fitted matte black high-collar jacket over dark charcoal top, dark fitted jeans, matte black ankle boots; style: photorealistic live-action 35mm cinema still";
            }
            const firstPara = s1.split(/\n\s*\[\s*shot\s*\d+\s*\]/i)[0].replace(/\s+/g, " ").trim();
            return firstPara.slice(0, 420);
        };

        let lastVlmCaptionErrorMsg = "";
        const ezRunVlmCharacterCaption = async (stObj, cid = "char_1") => {
            lastVlmCaptionErrorMsg = "";
            if (EZ_MULTI_PROMPT_RUNNER_STATE.running) {
                lastVlmCaptionErrorMsg = _mpBi("Active render in progress", "Aktiv rendering pågår");
                setStatus(_mpBi("⚠️ Wait until the active render finishes before running VLM Caption.", "⚠️ Vänta tills aktiv rendering är klar innan du kör VLM Caption."), "#fbbf24");
                return null;
            }
            const bank = (stObj && stObj.character_bank && typeof stObj.character_bank === "object") ? stObj.character_bank : {};
            const entry = (bank[cid] && typeof bank[cid] === "object") ? bank[cid] : {};
            const imgRef = (cid === "char_1" ? ezResolveSlot1HeroCharacterImage() : "")
                || String(entry.staged_input_name || entry.frame_path || "").trim()
                || ezResolveSlot1HeroCharacterImage();
            if (!imgRef) {
                lastVlmCaptionErrorMsg = _mpBi("No Slot 1 reference image selected", "Ingen referensbild vald i Slot 1");
                setStatus(_mpBi("⚠️ Select a clean reference image in EZ [13] Slot 1 (or Character Bank) first.", "⚠️ Välj först en ren referensbild i EZ [13] Slot 1 (eller Character Bank)."), "#fbbf24");
                return null;
            }
            const outfitRef = cid === "char_1" ? ezResolveSlot3OutfitImage() : "";
            const { vlmModel, lmEndpoint } = ezResolveActiveVlmSettingsFromNode02();
            const scene1Prompt = Array.isArray(stObj.scenes) && stObj.scenes[0] ? String(stObj.scenes[0].prompt || "") : "";
            setStatus(_mpBi(`🔍 Inspecting ${imgRef} to lock hair, eyes, accessories, style & full-body outfit...`, `🔍 Analyserar ${imgRef} för att låsa hår, ögon, accessoarer, stil & helkroppskläder...`), "#38bdf8");
            try {
                const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/caption_character_sheet", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        image_name: imgRef,
                        outfit_image_name: outfitRef,
                        project_id: stObj.project_id || "",
                        char_id: cid,
                        display_label: String(entry.display_label || ""),
                        existing_prompt: scene1Prompt,
                        vlm_model_name: vlmModel,
                        lm_studio_endpoint: lmEndpoint,
                        allow_vlm_vision: true,
                        synthesize_closeup_outfit: true,
                    }),
                });
                let data = null;
                try {
                    data = await resp.json();
                } catch (_parseErr) {
                    data = null;
                }
                if (!resp.ok || !data || data.status !== "ok") {
                    lastVlmCaptionErrorMsg = (data && data.message)
                        ? String(data.message)
                        : (resp.status === 404
                            ? _mpBi("Backend route not loaded yet (HTTP 404) — restart ComfyUI after patching.", "Backend-rutt ej laddad ännu (HTTP 404) — starta om ComfyUI efter patchen.")
                            : `HTTP ${resp.status}`);
                    setStatus(_mpBi(`⚠️ Caption notice: ${lastVlmCaptionErrorMsg}`, `⚠️ Caption-notis: ${lastVlmCaptionErrorMsg}`), "#fbbf24");
                    return null;
                }
                if (data.character_bank && typeof data.character_bank === "object") {
                    stObj.character_bank = data.character_bank;
                } else {
                    stObj.character_bank = Object.assign({}, bank, {
                        [cid]: Object.assign({}, entry, {
                            char_id: cid,
                            appearance_note: data.appearance_note || "",
                            hair_lock: data.hair_style || "",
                            outfit_lock: data.full_body_outfit || data.base_outfit || "",
                            art_style_lock: data.art_style || "",
                            framing_type: data.framing || "",
                            is_closeup: Boolean(data.is_closeup),
                            vlm_caption_source: data.source || "vlm_vision",
                        }),
                    });
                }
                persistState(stObj);
                renderCards();
                if (studioModalCtx && studioModalCtx.shell) {
                    const warnEl = studioModalCtx.shell.querySelector(".ez-mp-m-closeupwarn");
                    if (warnEl) {
                        if (data.is_closeup) {
                            warnEl.style.display = "block";
                            warnEl.textContent = _mpBi(
                                "⚠️ Close-up Slot 1 detected! Full-body outfit synthesized in caption — click '🧬 Full-Body Sheet → Pack' to lock real outfit pixels across Hard Cuts.",
                                "⚠️ Närbild upptäckt i Slot 1! Helkroppskläder har skapats i caption — klicka '🧬 Helkropps-Sheet → Pack' för att låsa kläderna visuellt i alla Hard Cuts."
                            );
                        } else {
                            warnEl.style.display = "none";
                        }
                    }
                }
                setStatus(_mpBi(`🔒 Hair & Outfit Locked (${data.source || "VLM"}): ${String(data.appearance_note || "").slice(0, 140)}`, `🔒 Hår & kläder låsta (${data.source || "VLM"}): ${String(data.appearance_note || "").slice(0, 140)}`), "#4ade80");
                return data;
            } catch (err) {
                lastVlmCaptionErrorMsg = String((err && err.message) || err || "Network error");
                setStatus(_mpBi(`⚠️ Caption notice: ${lastVlmCaptionErrorMsg}`, `⚠️ Caption-notis: ${lastVlmCaptionErrorMsg}`), "#fbbf24");
                return null;
            }
        };

        const ezOpenFullBodyCharacterSheetModal = (stObj, cid = "char_1") => {
            const bank = (stObj && stObj.character_bank && typeof stObj.character_bank === "object") ? stObj.character_bank : {};
            const entry = (bank[cid] && typeof bank[cid] === "object") ? bank[cid] : {};
            const slot1Ref = (cid === "char_1" ? ezResolveSlot1HeroCharacterImage() : "")
                || String(entry.staged_input_name || entry.frame_path || "").trim()
                || ezResolveSlot1HeroCharacterImage();
            if (!slot1Ref) {
                setStatus(_mpBi("⚠️ Select a clean character reference image in EZ [13] Slot 1 first.", "⚠️ Välj först en ren karaktärsbild i EZ [13] Slot 1."), "#fbbf24");
                return;
            }

            const existingOv = document.querySelector(".ez-mp-sheet-modal-ov");
            if (existingOv && existingOv.parentNode) existingOv.parentNode.removeChild(existingOv);

            const ovS = document.createElement("div");
            ovS.className = "ez-mp-sheet-modal-ov";
            ovS.style.cssText = "position:fixed;inset:0;z-index:100020;background:rgba(2,6,16,0.82);backdrop-filter:blur(4px);display:flex;align-items:center;justify-content:center;padding:18px;box-sizing:border-box;";
            const boxS = document.createElement("div");
            boxS.style.cssText = "width:min(880px,96vw);max-height:92vh;overflow-y:auto;background:#0a0f1d;border:1px solid #7c3aed;border-radius:10px;padding:16px 18px;color:#e2e8f0;display:flex;flex-direction:column;gap:11px;box-shadow:0 18px 48px rgba(0,0,0,0.75);font-family:system-ui,-apple-system,sans-serif;";
            ["wheel", "mousewheel", "mousedown", "pointerdown", "keydown", "keyup"].forEach(eN => {
                boxS.addEventListener(eN, ev => ev.stopPropagation(), false);
            });

            const charTitle = String(entry.display_label || `Character ${cid.replace(/^char_/i, "")}`).trim();
            const defaultTrigger = charTitle.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "hero_char";

            boxS.innerHTML = `
              <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;border-bottom:1px solid #1e293b;padding-bottom:8px;">
                <div>
                  <div style="font-size:14px;font-weight:800;color:#e9d5ff;">🧬 ${_mpBi("Full-Body Character Sheet ➔ Multi-Slot Hero RefPack + LoRA Dataset", "Helkropps Character Sheet ➔ Multi-Slot Hero RefPack + LoRA Dataset")}</div>
                  <div style="font-size:11px;color:#94a3b8;margin-top:2px;">${_mpBi(`Source anchor: ${ezEscHtml(slot1Ref)} · Locks Face + Hair Length + Full-Body Outfit across all Hard Cuts.`, `Källankare: ${ezEscHtml(slot1Ref)} · Låser ansikte + hårlängd + helkroppskläder över alla Hard Cuts.`)}</div>
                </div>
                <button type="button" class="ez-sh-close" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:5px;padding:4px 10px;font-size:12px;cursor:pointer;">✕</button>
              </div>
              <div style="display:flex;flex-direction:column;gap:6px;background:#0d1428;border:1px solid #1e3a8a;border-radius:7px;padding:8px 10px;">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;">
                  <span style="font-size:11.5px;font-weight:700;color:#93c5fd;">🎨 ${_mpBi("ComfyUI Image Model (Auto-Best from Civitai / Local Folders)", "ComfyUI Bildmodell (Auto-Bästa från Civitai / Lokala Mappar)")}</span>
                  <div style="display:flex;align-items:center;gap:6px;">
                    <span class="ez-sh-model-badge" style="font-size:10.5px;color:#4ade80;font-weight:600;">${_mpBi("Scanning local models...", "Scannar lokala modeller...")}</span>
                    <button type="button" class="ez-sh-rescan" style="background:#1e293b;color:#cbd5e1;border:1px solid #475569;border-radius:4px;padding:2px 8px;font-size:10.5px;font-weight:bold;cursor:pointer;">🔄 ${_mpBi("Rescan", "Scanna")}</button>
                  </div>
                </div>
                <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                  <select class="ez-sh-model-sel" style="flex:1;min-width:240px;background:#060a14;color:#f8fafc;border:1px solid #334155;border-radius:5px;padding:5px 8px;font-size:11.5px;"></select>
                  <span class="ez-sh-clipvae-info" style="font-size:10.5px;color:#94a3b8;font-family:monospace;"></span>
                </div>
              </div>
              <div style="display:flex;flex-direction:column;gap:5px;">
                <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                  <span style="font-size:11.5px;font-weight:700;color:#7dd3fc;">${_mpBi("🔒 Locked Character & Full-Body Wardrobe Caption (editable · VLM optional)", "🔒 Låst karaktärs- & helkropps-caption (redigerbar · VLM valfritt)")}</span>
                  <button type="button" class="ez-sh-recap" style="background:#0c2340;color:#7dd3fc;border:1px solid #0284c7;border-radius:4px;padding:3px 9px;font-size:11px;font-weight:bold;cursor:pointer;">🔍 ${_mpBi("Auto-Caption (VLM / Scene 1)", "Auto-Caption (VLM / Scen 1)")}</button>
                </div>
                <textarea class="ez-sh-note" rows="3" style="width:100%;box-sizing:border-box;background:#060a14;color:#f1f5f9;border:1px solid #334155;border-radius:6px;padding:7px 9px;font-size:11.5px;line-height:1.45;resize:vertical;" placeholder="${_mpBi("Describe hair, eyes, accessories, full-body outfit & art style — or click Auto-Caption...", "Beskriv hår, ögon, accessoarer, helkroppskläder & stil — eller klicka Auto-Caption...")}"></textarea>
              </div>
              <div class="ez-sh-grid" style="display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;">
                <div class="ez-sh-slot" data-view="slot1_identity" style="background:#060911;border:1px solid #334155;border-radius:6px;padding:6px;display:flex;flex-direction:column;gap:4px;">
                  <div style="font-size:10px;font-weight:bold;color:#38bdf8;">1. Slot 1 Anchor</div>
                  <div class="ez-sh-imgbox" style="aspect-ratio:3/4;background:#0f172a;border-radius:4px;overflow:hidden;display:flex;align-items:center;justify-content:center;font-size:10px;color:#64748b;">Slot 1</div>
                </div>
                <div class="ez-sh-slot" data-view="front_full" style="background:#060911;border:1px solid #334155;border-radius:6px;padding:6px;display:flex;flex-direction:column;gap:4px;">
                  <div style="font-size:10px;font-weight:bold;color:#a855f7;">2. Front Full-Body</div>
                  <div class="ez-sh-imgbox" style="aspect-ratio:3/4;background:#0f172a;border-radius:4px;overflow:hidden;display:flex;align-items:center;justify-content:center;font-size:10px;color:#64748b;">${_mpBi("Pending", "Väntar")}</div>
                </div>
                <div class="ez-sh-slot" data-view="three_quarter_outfit" style="background:#060911;border:1px solid #334155;border-radius:6px;padding:6px;display:flex;flex-direction:column;gap:4px;">
                  <div style="font-size:10px;font-weight:bold;color:#a855f7;">3. 3/4 Outfit View</div>
                  <div class="ez-sh-imgbox" style="aspect-ratio:3/4;background:#0f172a;border-radius:4px;overflow:hidden;display:flex;align-items:center;justify-content:center;font-size:10px;color:#64748b;">${_mpBi("Pending", "Väntar")}</div>
                </div>
                <div class="ez-sh-slot" data-view="profile_full" style="background:#060911;border:1px solid #334155;border-radius:6px;padding:6px;display:flex;flex-direction:column;gap:4px;">
                  <div style="font-size:10px;font-weight:bold;color:#a855f7;">4. Profile & Hair</div>
                  <div class="ez-sh-imgbox" style="aspect-ratio:3/4;background:#0f172a;border-radius:4px;overflow:hidden;display:flex;align-items:center;justify-content:center;font-size:10px;color:#64748b;">${_mpBi("Pending", "Väntar")}</div>
                </div>
              </div>
              <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:#0d1324;border:1px solid #1e293b;border-radius:6px;padding:8px 10px;">
                <label style="display:flex;align-items:center;gap:6px;font-size:11.5px;color:#fde68a;cursor:pointer;font-weight:600;">
                  <input type="checkbox" class="ez-sh-lora-chk" style="width:15px;height:15px;" />
                  <span>📦 ${_mpBi("Also export LoRA training dataset (RAW_SAMPLE_DROPS/ + .txt captions)", "Exportera även som LoRA-dataset (RAW_SAMPLE_DROPS/ + .txt captions)")}</span>
                </label>
                <label style="display:flex;align-items:center;gap:5px;font-size:11px;color:#94a3b8;">
                  <span>${_mpBi("Trigger:", "Trigger:")}</span>
                  <input type="text" class="ez-sh-trigger" value="${ezEscHtml(defaultTrigger)}" style="width:130px;background:#060a14;color:#f8fafc;border:1px solid #334155;border-radius:4px;padding:3px 7px;font-size:11px;font-family:monospace;" />
                </label>
              </div>
              <div class="ez-sh-status" style="font-size:11.5px;color:#7dd3fc;min-height:18px;line-height:1.4;"></div>
              <div style="display:flex;align-items:center;justify-content:flex-end;gap:8px;flex-wrap:wrap;">
                <button type="button" class="ez-sh-bakeonly" style="background:#1e293b;color:#e2e8f0;border:1px solid #475569;border-radius:6px;padding:7px 12px;font-size:11.5px;font-weight:bold;cursor:pointer;">⚡ ${_mpBi("Bake Pack / LoRA from Current Views", "Baka Pack / LoRA från nuvarande vyer")}</button>
                <button type="button" class="ez-sh-genbake" style="background:linear-gradient(90deg,#7c3aed,#2563eb);color:#fff;border:none;border-radius:6px;padding:8px 16px;font-size:12px;font-weight:bold;cursor:pointer;">🚀 ${_mpBi("Generate 3 Full-Body Views & Bake Multi-Slot RefPack", "Generera 3 helkroppsvyer & baka Multi-Slot RefPack")}</button>
              </div>
            `;
            ovS.appendChild(boxS);
            document.body.appendChild(ovS);

            const closeSh = () => { if (ovS.parentNode) ovS.parentNode.removeChild(ovS); };
            boxS.querySelector(".ez-sh-close").onclick = closeSh;
            ovS.addEventListener("mousedown", (ev) => { if (ev.target === ovS) closeSh(); });

            const noteEl = boxS.querySelector(".ez-sh-note");
            const statusSh = boxS.querySelector(".ez-sh-status");
            const loraChk = boxS.querySelector(".ez-sh-lora-chk");
            const trigInp = boxS.querySelector(".ez-sh-trigger");
            const recapBtn = boxS.querySelector(".ez-sh-recap");
            const genBakeBtn = boxS.querySelector(".ez-sh-genbake");
            const bakeOnlyBtn = boxS.querySelector(".ez-sh-bakeonly");
            const modelSel = boxS.querySelector(".ez-sh-model-sel");
            const modelBadge = boxS.querySelector(".ez-sh-model-badge");
            const clipVaeInfo = boxS.querySelector(".ez-sh-clipvae-info");
            const rescanBtn = boxS.querySelector(".ez-sh-rescan");

            noteEl.value = String(entry.appearance_note || "");
            let discoveredModelsMap = {};
            let discoveredBestModel = null;
            let latestCaptionData = {
                hair_style: String(entry.hair_lock || ""),
                full_body_outfit: String(entry.outfit_lock || ""),
                art_style: String(entry.art_style_lock || ""),
                framing: String(entry.framing_type || ""),
                sheet_prompts: null,
            };
            const generatedViews = [];

            const updateSelectedModelBadge = () => {
                const selVal = String((modelSel && modelSel.value) || "").trim();
                const info = discoveredModelsMap[selVal] || null;
                if (info) {
                    const topMark = (discoveredBestModel && discoveredBestModel.name === info.name) ? "🏆 AUTO-BEST · " : "";
                    modelBadge.style.color = "#4ade80";
                    modelBadge.textContent = `${topMark}${info.arch_label || info.clip_type || "Image"}`;
                    const cShort = info.clip_name ? String(info.clip_name).split(/[\\/]/).pop() : "Auto";
                    const vShort = info.vae_name ? String(info.vae_name).split(/[\\/]/).pop() : "Auto";
                    clipVaeInfo.textContent = `CLIP: ${cShort} · VAE: ${vShort}`;
                } else if (selVal) {
                    const cls = ezClassifyImageModelLabel(selVal, "");
                    modelBadge.style.color = "#38bdf8";
                    modelBadge.textContent = `${cls.label} (EZ [03])`;
                    clipVaeInfo.textContent = _mpBi("Using active EZ [03] CLIP & VAE", "Använder aktiv EZ [03] CLIP & VAE");
                } else {
                    modelBadge.style.color = "#fbbf24";
                    modelBadge.textContent = _mpBi("Using active EZ [03] pipeline", "Använder aktiv EZ [03] pipeline");
                    clipVaeInfo.textContent = "";
                }
            };

            const scanLocalComfyModels = async () => {
                if (rescanBtn) rescanBtn.disabled = true;
                modelBadge.style.color = "#38bdf8";
                modelBadge.textContent = _mpBi("Scanning Civitai & local folders...", "Scannar Civitai & lokala mappar...");
                const n03 = ezFindSiblingNodeByBaseType(node, "EZCinematrixImageModelAndLoraSplitter");
                const curUnet03 = (n03 && Array.isArray(n03.widgets))
                    ? String((n03.widgets.find(w => w && w.name === "unet_name") || {}).value || "").trim()
                    : "";
                const { vlmModel } = ezResolveActiveVlmSettingsFromNode02();
                discoveredModelsMap = {};
                discoveredBestModel = null;
                let modelsList = [];
                try {
                    const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/discover_sheet_models", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            current_image_unet: curUnet03,
                            current_vlm: vlmModel,
                        }),
                    });
                    if (resp && resp.ok) {
                        const mData = await resp.json();
                        if (mData && mData.status === "ok" && Array.isArray(mData.image_models)) {
                            modelsList = mData.image_models;
                            discoveredBestModel = mData.recommended_image_model || modelsList[0] || null;
                        }
                    }
                } catch (_scanErr) {
                    modelsList = [];
                }
                // Fallback to EZ [03]'s own unet_name dropdown values if backend route isn't active yet
                if (!modelsList.length && n03 && Array.isArray(n03.widgets)) {
                    const wU03 = n03.widgets.find(w => w && w.name === "unet_name");
                    const vals = (wU03 && wU03.options && Array.isArray(wU03.options.values)) ? wU03.options.values : [];
                    for (const vn of vals) {
                        const s = String(vn || "").trim();
                        if (!s || s.toLowerCase() === "none") continue;
                        const cls = ezClassifyImageModelLabel(s, "");
                        modelsList.push({
                            name: s,
                            short_name: cls.filename || s,
                            arch_label: cls.label,
                            clip_type: cls.label.toLowerCase().includes("flux") ? "flux" : (cls.label.toLowerCase().includes("sdxl") ? "sdxl" : "krea2"),
                            clip_skip: -1,
                            clip_name: "",
                            vae_name: "",
                            is_optimal: s === curUnet03,
                            is_current: s === curUnet03,
                        });
                    }
                    discoveredBestModel = modelsList.find(m => m.is_current) || modelsList[0] || null;
                }
                modelSel.innerHTML = "";
                if (modelsList.length > 0) {
                    modelsList.forEach((m, idxM) => {
                        discoveredModelsMap[m.name] = m;
                        const opt = document.createElement("option");
                        opt.value = m.name;
                        const star = idxM === 0 ? "🏆 " : (m.is_current ? "✓ " : "");
                        const szTxt = Number(m.size_mb) > 50 ? ` · ${(Number(m.size_mb) / 1024).toFixed(1)} GB` : "";
                        opt.textContent = `${star}[${m.arch_label || "Image"}] ${m.short_name || m.name}${szTxt}`;
                        modelSel.appendChild(opt);
                    });
                    modelSel.value = (discoveredBestModel && discoveredBestModel.name) || modelsList[0].name;
                } else {
                    const opt = document.createElement("option");
                    opt.value = "";
                    opt.textContent = _mpBi("Active EZ [03] Image Model", "Aktiv EZ [03] Bildmodell");
                    modelSel.appendChild(opt);
                }
                updateSelectedModelBadge();
                if (rescanBtn) rescanBtn.disabled = false;
            };
            modelSel.onchange = updateSelectedModelBadge;
            if (rescanBtn) rescanBtn.onclick = scanLocalComfyModels;

            const setSlotThumb = (viewKey, urlStr) => {
                const slotBox = boxS.querySelector(`.ez-sh-slot[data-view="${viewKey}"] .ez-sh-imgbox`);
                if (!slotBox) return;
                slotBox.innerHTML = "";
                const im = document.createElement("img");
                im.src = urlStr;
                im.style.cssText = "width:100%;height:100%;object-fit:cover;display:block;";
                slotBox.appendChild(im);
            };
            const spSlot1 = ezSplitInputRelPath(slot1Ref);
            setSlotThumb("slot1_identity", buildViewUrl(spSlot1.filename, spSlot1.subfolder, "input") + `&_rev=${Date.now()}`);
            if (entry.sheet_views && typeof entry.sheet_views === "object" && stObj.project_id) {
                for (const vk of ["front_full", "three_quarter_outfit", "profile_full"]) {
                    if (entry.sheet_views[vk]) {
                        setSlotThumb(vk, `/ez_cinematrix/multi_prompt/character_sheet/preview?project_id=${encodeURIComponent(stObj.project_id)}&char_id=${encodeURIComponent(cid)}&view_key=${encodeURIComponent(vk)}&rev=${Date.now()}`);
                        generatedViews.push({ view_key: vk, path: String(entry.sheet_views[vk]) });
                    }
                }
            }

            const runRecap = async () => {
                recapBtn.disabled = true;
                statusSh.style.color = "#38bdf8";
                statusSh.textContent = _mpBi("🔍 Preparing full-body character caption (local VLM / Scene 1)...", "🔍 Förbereder helkropps-caption (lokal VLM / Scen 1)...");
                try {
                    const cData = await ezRunVlmCharacterCaption(stObj, cid);
                    if (cData) {
                        latestCaptionData = cData;
                        noteEl.value = String(cData.appearance_note || noteEl.value || ezBuildClientFallbackCaptionFromScene1(stObj));
                        statusSh.style.color = "#4ade80";
                        if (cData.vlm_used) {
                            statusSh.textContent = _mpBi(
                                `✅ VLM Caption locked (${cData.framing || "portrait"}). Ready to generate 3 full-body views with ComfyUI!`,
                                `✅ VLM-caption låst (${cData.framing || "porträtt"}). Redo att generera 3 helkroppsvyer med ComfyUI!`
                            );
                        } else {
                            statusSh.textContent = _mpBi(
                                `✅ Caption auto-filled from Scene 1 + Slot 1 (${cData.framing || "portrait"}) · ComfyUI is ready to generate the 3 views immediately!`,
                                `✅ Caption ifylld från Scen 1 + Slot 1 (${cData.framing || "porträtt"}) · ComfyUI är redo att generera de 3 vyerna direkt!`
                            );
                        }
                    } else {
                        if (!noteEl.value.trim()) {
                            noteEl.value = ezBuildClientFallbackCaptionFromScene1(stObj);
                        }
                        statusSh.style.color = "#38bdf8";
                        const reasonHint = lastVlmCaptionErrorMsg ? ` (${lastVlmCaptionErrorMsg})` : "";
                        statusSh.textContent = _mpBi(
                            `ℹ️ Caption filled from Scene 1${reasonHint} — ComfyUI image generation works directly without VLM. Click Generate!`,
                            `ℹ️ Caption ifylld från Scen 1${reasonHint} — ComfyUI bildgenerering körs direkt utan VLM. Klicka Generera!`
                        );
                    }
                } finally {
                    recapBtn.disabled = false;
                }
            };
            recapBtn.onclick = runRecap;
            scanLocalComfyModels();
            if (!noteEl.value.trim()) {
                runRecap();
            }

            const bakeRefPackAndLora = async () => {
                const node05 = ezFindSiblingNodeByBaseType(node, "EZCinematrixVideoEngineAndLoraStack");
                const vaeName = node05 && Array.isArray(node05.widgets)
                    ? String((node05.widgets.find(w => w && w.name === "video_vae_name") || {}).value || "").trim()
                    : "";
                const cleanPid = (stObj.project_id || "movie").replace(/[^a-zA-Z0-9_-]+/g, "_");
                const packName = `${cleanPid}_${cid}_fullbody_pack`;
                statusSh.style.color = "#38bdf8";
                statusSh.textContent = _mpBi(`🧬 Encoding Multi-Slot RefPack (${1 + generatedViews.length} views: character + outfit)...`, `🧬 Kodar Multi-Slot RefPack (${1 + generatedViews.length} vyer: character + outfit)...`);
                const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/build_character_sheet_refpack", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        slot1_image_name: slot1Ref,
                        sheet_images: generatedViews,
                        pack_name: packName,
                        project_id: stObj.project_id || "",
                        char_id: cid,
                        display_label: charTitle,
                        appearance_note: noteEl.value.trim(),
                        hair_lock: String(latestCaptionData.hair_style || ""),
                        outfit_lock: String(latestCaptionData.full_body_outfit || latestCaptionData.base_outfit || ""),
                        art_style_lock: String(latestCaptionData.art_style || ""),
                        framing_type: String(latestCaptionData.framing || "full_body"),
                        vae_name: vaeName,
                        default_strength: 1.0,
                        default_copies: 2,
                        export_lora_dataset: Boolean(loraChk.checked),
                        lora_trigger_word: String(trigInp.value || defaultTrigger).trim(),
                    }),
                });
                const bData = await resp.json();
                if (!resp.ok || !bData || bData.status !== "ok") {
                    throw new Error((bData && bData.message) || "RefPack bake failed");
                }
                if (Array.isArray(bData.refpacks) && bData.refpacks.length > 0) {
                    EZ_MULTI_PROMPT_RUNNER_STATE.cachedRefpacks = bData.refpacks;
                    EZ_MULTI_PROMPT_RUNNER_STATE.refpacksLoaded = true;
                }
                if (bData.character_bank && typeof bData.character_bank === "object") {
                    stObj.character_bank = bData.character_bank;
                }
                if (bData.filename && cid === "char_1") {
                    stObj.hero_character_refpack = bData.filename;
                    const n13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
                    if (n13 && Array.isArray(n13.widgets)) {
                        for (const wN of ["h3_refpack_file", "h3_refpack_b_file"]) {
                            const ww = n13.widgets.find(w => w && w.name === wN);
                            if (ww && ww.options && Array.isArray(ww.options.values) && !ww.options.values.includes(bData.filename)) {
                                ww.options.values.push(bData.filename);
                            }
                        }
                        ezSetNodeWidgetValue(n13, "h3_refpack_file", bData.filename);
                    }
                }
                persistState(stObj);
                renderCards();
                const loraMsg = bData.lora_dataset_dir
                    ? ` · 📦 LoRA Dataset: ${bData.lora_dataset_dir}`
                    : "";
                const okTxt = _mpBi(
                    `✅ Multi-Slot Hero RefPack ready (${bData.slot_count || 1} views: ${(bData.roles || []).join(", ")}): ${bData.filename || "(LoRA only)"}${loraMsg}`,
                    `✅ Multi-Slot Hero RefPack klar (${bData.slot_count || 1} vyer: ${(bData.roles || []).join(", ")}): ${bData.filename || "(endast LoRA)"}${loraMsg}`
                );
                statusSh.style.color = "#4ade80";
                statusSh.textContent = okTxt;
                setStatus(okTxt, "#4ade80");
            };

            bakeOnlyBtn.onclick = async () => {
                bakeOnlyBtn.disabled = true;
                genBakeBtn.disabled = true;
                try {
                    await bakeRefPackAndLora();
                } catch (err) {
                    statusSh.style.color = "#f87171";
                    statusSh.textContent = `⚠️ ${err.message || err}`;
                } finally {
                    bakeOnlyBtn.disabled = false;
                    genBakeBtn.disabled = false;
                }
            };

            genBakeBtn.onclick = async () => {
                if (EZ_MULTI_PROMPT_RUNNER_STATE.running) {
                    statusSh.style.color = "#fbbf24";
                    statusSh.textContent = _mpBi("⚠️ Wait until the active sequence render completes first.", "⚠️ Vänta tills den aktiva sekvensrenderingen är klar först.");
                    return;
                }
                genBakeBtn.disabled = true;
                bakeOnlyBtn.disabled = true;
                EZ_MULTI_PROMPT_RUNNER_STATE.running = true;

                const n01 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCanvasIngest");
                const n02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                    ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
                const n03 = ezFindSiblingNodeByBaseType(node, "EZCinematrixImageModelAndLoraSplitter");
                const n13 = ezFindSiblingNodeByBaseType(node, "EZCinematrixOmniReferenceLoader");
                const n14 = ezFindSiblingNodeByBaseType(node, "EZCinematrixPipelineSwitchboard");
                const snapW = (nd, wName) => {
                    if (!nd || !Array.isArray(nd.widgets)) return undefined;
                    const ww = nd.widgets.find(w => w && w.name === wName);
                    return ww ? ww.value : undefined;
                };
                const ensureAndSetW = (nd, wName, val) => {
                    if (!nd || !Array.isArray(nd.widgets) || val === undefined || val === null || val === "") return false;
                    const ww = nd.widgets.find(w => w && w.name === wName);
                    if (!ww) return false;
                    if (ww.options && Array.isArray(ww.options.values) && !ww.options.values.includes(val)) {
                        ww.options.values.push(val);
                    }
                    return ezSetNodeWidgetValue(nd, wName, val);
                };
                const saved = {
                    n01Mode: snapW(n01, "generation_mode"),
                    n01Src: snapW(n01, "source_image"),
                    n02Prompt: snapW(n02, "user_input"),
                    n02Queue: snapW(n02, "multi_prompt_queue_json"),
                    n03Unet: snapW(n03, "unet_name"),
                    n03ClipType: snapW(n03, "clip_type"),
                    n03Clip: snapW(n03, "clip_name"),
                    n03Vae: snapW(n03, "vae_name"),
                    n03ClipSkip: snapW(n03, "stop_at_clip_layer"),
                    n13S1: snapW(n13, "slot1_master_image"),
                    n13S2: snapW(n13, "slot2_person_image"),
                    n14Exec: snapW(n14, "pipeline_execution_mode"),
                    n14Behav: snapW(n14, "bypass_behavior"),
                    n14Krea: snapW(n14, "enable_krea2_image_03_04"),
                    n14Omni: snapW(n14, "enable_omni_reference_13"),
                    n14Vid: snapW(n14, "enable_minimax_video_05_08"),
                    n14Suno: snapW(n14, "enable_suno_music_12"),
                    n14Tl17: snapW(n14, "enable_multitrack_timeline_17"),
                };
                try {
                    const noteTxt = noteEl.value.trim() || ezBuildClientFallbackCaptionFromScene1(stObj);
                    if (!noteEl.value.trim()) noteEl.value = noteTxt;
                    const spMap = (latestCaptionData && latestCaptionData.sheet_prompts) || {
                        front_full: `Full-body front-facing character reference photograph of the exact same subject (${noteTxt}). Head-to-toe framing, neutral standing pose, clean studio backdrop, even key lighting, photorealistic live-action 35mm cinema still.`,
                        three_quarter_outfit: `Full-body three-quarter wardrobe reference photograph of the exact same subject (${noteTxt}). Head-to-toe framing turned 35 degrees showing full outfit from collar to boots, clean neutral studio backdrop, even lighting.`,
                        profile_full: `Full-body side-profile to back-three-quarter reference photograph of the exact same subject (${noteTxt}). Head-to-toe framing showing exact full hair length and matching full outfit silhouette, neutral studio backdrop.`,
                    };

                    // Apply selected best local ComfyUI Image Model (+ compatible CLIP/VAE) onto EZ [03]
                    const chosenModelName = String((modelSel && modelSel.value) || "").trim();
                    const chosenInfo = chosenModelName ? (discoveredModelsMap[chosenModelName] || null) : null;
                    if (n03 && chosenModelName && chosenModelName !== String(saved.n03Unet || "").trim()) {
                        ensureAndSetW(n03, "unet_name", chosenModelName);
                        if (chosenInfo) {
                            if (chosenInfo.clip_type) ensureAndSetW(n03, "clip_type", chosenInfo.clip_type);
                            if (chosenInfo.clip_name) ensureAndSetW(n03, "clip_name", chosenInfo.clip_name);
                            if (chosenInfo.vae_name) ensureAndSetW(n03, "vae_name", chosenInfo.vae_name);
                            if (Number.isFinite(Number(chosenInfo.clip_skip))) ezSetNodeWidgetValue(n03, "stop_at_clip_layer", Number(chosenInfo.clip_skip));
                        }
                    }

                    // Switch pipeline temporarily to fast Image-Only mode via EZ [14] (Krea-2/Image ON, Video 05-08 & Suno 12 & Timeline 17 OFF)
                    if (n14) {
                        const wBehav14 = n14.widgets && n14.widgets.find(w => w && w.name === "bypass_behavior");
                        if (wBehav14 && wBehav14.options && Array.isArray(wBehav14.options.values)) {
                            const bypassOpt = wBehav14.options.values.find(v => /bypass_mode_4|bypass/i.test(String(v)) && !/mute/i.test(String(v)));
                            if (bypassOpt) ezSetNodeWidgetValue(n14, "bypass_behavior", bypassOpt);
                        }
                        const wMode14 = n14.widgets && n14.widgets.find(w => w && w.name === "pipeline_execution_mode");
                        if (wMode14 && wMode14.options && Array.isArray(wMode14.options.values)) {
                            const customOpt = wMode14.options.values.find(v => /custom_manual_switches/i.test(String(v)));
                            if (customOpt) ezSetNodeWidgetValue(n14, "pipeline_execution_mode", customOpt);
                        }
                        ezSetNodeWidgetValue(n14, "enable_krea2_image_03_04", true);
                        ezSetNodeWidgetValue(n14, "enable_omni_reference_13", true);
                        ezSetNodeWidgetValue(n14, "enable_minimax_video_05_08", false);
                        ezSetNodeWidgetValue(n14, "enable_suno_music_12", false);
                        ezSetNodeWidgetValue(n14, "enable_multitrack_timeline_17", false);
                        syncEzSwitchboardToGraph(n14);
                    }
                    if (n01 && Array.isArray(n01.widgets)) {
                        const wM01 = n01.widgets.find(w => w && w.name === "generation_mode");
                        const t2iOpt = wM01 && wM01.options && Array.isArray(wM01.options.values)
                            ? wM01.options.values.find(v => /^T2I|text_to_image/i.test(String(v)))
                            : null;
                        if (t2iOpt) ezSetNodeWidgetValue(n01, "generation_mode", t2iOpt);
                        ezSetNodeWidgetValue(n01, "source_image", "None");
                    }
                    // Anchor Slot 1 photo into EZ [13] Slot 2 (slot2_person_image) and release Slot 1 crop lock (slot1_master_image = None)
                    // so EZ [03-04] generates clean full-body framing with the exact same face from Slot 1!
                    if (n13 && Array.isArray(n13.widgets)) {
                        ensureAndSetW(n13, "slot2_person_image", slot1Ref);
                        ezSetNodeWidgetValue(n13, "slot1_master_image", "None");
                    }

                    const activeModelShort = (chosenInfo && chosenInfo.short_name)
                        || (chosenModelName ? chosenModelName.split(/[\\/]/).pop() : ezResolveActiveImageModelInfoForNode(node).label);
                    generatedViews.length = 0;
                    const viewSteps = [
                        { key: "front_full", label: "2/4 Front Full-Body" },
                        { key: "three_quarter_outfit", label: "3/4 Outfit View" },
                        { key: "profile_full", label: "4/4 Profile & Hair" },
                    ];
                    for (let idxV = 0; idxV < viewSteps.length; idxV++) {
                        const step = viewSteps[idxV];
                        statusSh.style.color = "#fbbf24";
                        statusSh.textContent = _mpBi(
                            `🎨 Rendering ${step.label} (${idxV + 1}/3) via ComfyUI [${activeModelShort}]...`,
                            `🎨 Renderar ${step.label} (${idxV + 1}/3) via ComfyUI [${activeModelShort}]...`
                        );
                        if (n02) {
                            ezSetNodeWidgetValue(n02, "user_input", spMap[step.key]);
                            ezSetNodeWidgetValue(n02, "multi_prompt_queue_json", "");
                        }
                        const waitP = ezWaitForSingleComfyQueueCompletion(null);
                        await app.queuePrompt(0, 1);
                        const resV = await waitP;
                        const imgs = Array.isArray(resV && resV.images) ? resV.images : [];
                        if (imgs.length > 0 && imgs[0] && imgs[0].filename) {
                            const imObj = imgs[0];
                            const relName = imObj.subfolder ? `${imObj.subfolder}/${imObj.filename}` : imObj.filename;
                            generatedViews.push({ view_key: step.key, image_name: relName });
                            setSlotThumb(step.key, buildViewUrl(imObj.filename, imObj.subfolder || "", imObj.type || "output") + `&_rev=${Date.now()}`);
                        }
                    }
                    await bakeRefPackAndLora();
                } catch (err) {
                    statusSh.style.color = "#f87171";
                    statusSh.textContent = `⚠️ ${err.message || err}`;
                } finally {
                    if (n14) {
                        if (saved.n14Behav !== undefined) ezSetNodeWidgetValue(n14, "bypass_behavior", saved.n14Behav);
                        if (saved.n14Exec !== undefined) ezSetNodeWidgetValue(n14, "pipeline_execution_mode", saved.n14Exec);
                        if (saved.n14Krea !== undefined) ezSetNodeWidgetValue(n14, "enable_krea2_image_03_04", saved.n14Krea);
                        if (saved.n14Omni !== undefined) ezSetNodeWidgetValue(n14, "enable_omni_reference_13", saved.n14Omni);
                        if (saved.n14Vid !== undefined) ezSetNodeWidgetValue(n14, "enable_minimax_video_05_08", saved.n14Vid);
                        if (saved.n14Suno !== undefined) ezSetNodeWidgetValue(n14, "enable_suno_music_12", saved.n14Suno);
                        if (saved.n14Tl17 !== undefined) ezSetNodeWidgetValue(n14, "enable_multitrack_timeline_17", saved.n14Tl17);
                        syncEzSwitchboardToGraph(n14);
                    }
                    if (n03) {
                        if (saved.n03Unet !== undefined) ezSetNodeWidgetValue(n03, "unet_name", saved.n03Unet);
                        if (saved.n03ClipType !== undefined) ezSetNodeWidgetValue(n03, "clip_type", saved.n03ClipType);
                        if (saved.n03Clip !== undefined) ezSetNodeWidgetValue(n03, "clip_name", saved.n03Clip);
                        if (saved.n03Vae !== undefined) ezSetNodeWidgetValue(n03, "vae_name", saved.n03Vae);
                        if (saved.n03ClipSkip !== undefined) ezSetNodeWidgetValue(n03, "stop_at_clip_layer", saved.n03ClipSkip);
                    }
                    if (n01) {
                        if (saved.n01Mode !== undefined) ezSetNodeWidgetValue(n01, "generation_mode", saved.n01Mode);
                        if (saved.n01Src !== undefined) ezSetNodeWidgetValue(n01, "source_image", saved.n01Src);
                    }
                    if (n02) {
                        if (saved.n02Prompt !== undefined) ezSetNodeWidgetValue(n02, "user_input", saved.n02Prompt);
                        if (saved.n02Queue !== undefined) ezSetNodeWidgetValue(n02, "multi_prompt_queue_json", saved.n02Queue);
                    }
                    if (n13) {
                        if (saved.n13S1 !== undefined) ezSetNodeWidgetValue(n13, "slot1_master_image", saved.n13S1);
                        if (saved.n13S2 !== undefined) ezSetNodeWidgetValue(n13, "slot2_person_image", saved.n13S2);
                    }
                    EZ_MULTI_PROMPT_RUNNER_STATE.running = false;
                    genBakeBtn.disabled = false;
                    bakeOnlyBtn.disabled = false;
                }
            };
        };

        addBtn.onclick = () => {
            const st = node._ezMpState || makeDefaultState();
            const nIdx = st.scenes.length + 1;
            const strat = st.continuity_strategy || "auto_location";
            const defCont = st.mode === "image_batch"
                ? "standalone"
                : (nIdx === 1
                    ? (ezHasCleanSlot1ImageForNode(node) ? "seamless_i2v_direct" : "start")
                    : (strat === "always_krea2_i2i" ? "seamless_frame_and_refpack" : "seamless_i2v_direct"));
            st.scenes.push({
                id: `scene_${String(nIdx).padStart(2, "0")}`,
                index: nIdx,
                enabled: true,
                prompt: "",
                negative_override: "",
                refpack_file: "Follow [13]",
                refpack_b_file: "None",
                refpack_roles: { character: true, outfit: true, location: true, item: true, style: true, voice: true },
                outfit_auto_disabled: false,
                refpack_role_filter: "ALL",
                continuity_mode: defCont,
                duration_sec: 10,
                bgm_loop_file: "Follow Global",
                bgm_volume_db: null,
                seed_offset: 0,
                status: "pending",
                video_path: "",
                last_frame_path: "",
                staged_input_name: "",
            });
            persistState(st);
            renderCards();
        };

        const formatSplitSummary = (cards) => {
            const totalShots = cards.reduce((acc, c) => acc + (Number(c.shot_count) || 0), 0);
            const totalSec = cards.reduce((acc, c) => acc + (Number(c.duration_sec) || 0), 0);
            const directCuts = cards.filter(c => c.continuity_mode === "seamless_i2v_direct").length;
            const hardCuts = cards.filter(c => c.continuity_mode === "hard_cut_refpack_only").length;
            const dedups = cards.filter(c => c.boilerplate_deduped).length;
            const parts = [`${cards.length} scenes`];
            if (totalShots > 0) parts.push(`${totalShots} shots`);
            if (totalSec > 0) parts.push(`${Math.round(totalSec)}s`);
            if (directCuts > 0) parts.push(`${directCuts} Direct I2V`);
            if (hardCuts > 0) parts.push(`${hardCuts} Hard Cuts`);
            if (dedups > 0) parts.push(`${dedups} deduped`);
            return parts.join(" · ");
        };

        if (vibeBtn && vibeDrawer) {
            vibeBtn.onclick = () => {
                const open = vibeDrawer.style.display !== "none";
                vibeDrawer.style.display = open ? "none" : "flex";
                if (!open) {
                    pasteDrawer.style.display = "none";
                    const st = node._ezMpState || makeDefaultState();
                    if (vibeTa && !vibeTa.value && st.vibe_last_prompt) vibeTa.value = st.vibe_last_prompt;
                    if (vibeTa) vibeTa.focus();
                }
            };
        }
        if (vibeCancel && vibeDrawer) {
            vibeCancel.onclick = () => { vibeDrawer.style.display = "none"; };
        }
        if (vibeApply) {
            vibeApply.onclick = async () => {
                const st = node._ezMpState || makeDefaultState();
                const idea = String((vibeTa && vibeTa.value) || "").trim();
                if (!idea) {
                    setStatus(_mpBi("⚠️ Enter a short vibe idea first (e.g. \"sad girl in a futuristic city\").", "⚠️ Skriv en kort vibe-idé först (t.ex. \"sad girl in a futuristic city\")."), "#fbbf24");
                    return;
                }
                const scCount = Math.max(1, Math.min(12, parseInt((vibeCountInp && vibeCountInp.value) || "4", 10) || 4));
                const scDurMode = String((vibeDurSel && vibeDurSel.value) || "20");
                const dlgMode = String((vibeDlgSel && vibeDlgSel.value) || "follow_02");
                const insMode = String((vibeInsertSel && vibeInsertSel.value) || "replace");
                st.vibe_last_prompt = idea;
                st.vibe_scene_count = scCount;
                st.vibe_scene_duration_mode = scDurMode;
                st.vibe_dialogue_mode = dlgMode;

                const origLabel = vibeApply.textContent;
                vibeApply.disabled = true;
                vibeApply.textContent = _mpBi("⏳ Allan Ballan writing script...", "⏳ Allan Ballan bygger manus...");
                setStatus(_mpBi(`✨ Allan Ballan generating ${scCount} scene cards from your vibe idea...`, `✨ Allan Ballan skapar ${scCount} scenkort från din vibe-idé...`), "#e879f9");
                try {
                    const cfg = ezMpCollectActive02And06Settings(node);
                    const resp = await api.fetchApi("/ez_cinematrix/multi_prompt/vibe_expand_script", {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({
                            vibe_prompt: idea,
                            scene_count: scCount,
                            scene_duration_mode: scDurMode,
                            temporal_window_horizon: cfg.temporal_window_horizon,
                            dialogue_mode: dlgMode,
                            continuity_strategy: st.continuity_strategy || "auto_location",
                            style_target: cfg.style_target,
                            lighting_ambient: cfg.lighting_ambient,
                            camera_movement: cfg.camera_movement,
                            camera_zoom: cfg.camera_zoom,
                            subject_1_age: cfg.subject_1_age,
                            audio_soundtrack_mode: cfg.audio_soundtrack_mode,
                            content_rating_mode: cfg.content_rating_mode,
                            vlm_model_name: cfg.vlm_model_name,
                            lm_studio_endpoint: cfg.lm_studio_endpoint,
                            has_hero_slot1: cfg.has_hero_slot1,
                            default_refpack: st.hero_character_refpack || "Follow [13]",
                            compiler_seed: cfg.compiler_seed,
                            use_llm: true,
                        }),
                    });
                    const data = await resp.json();
                    if (resp.ok && data && data.status === "ok" && Array.isArray(data.scenes) && data.scenes.length > 0) {
                        const incoming = data.scenes.map((c, ci) => Object.assign({
                            paused_shots: [],
                            video_path: "",
                            last_frame_path: "",
                            staged_input_name: "",
                        }, c, {
                            id: `scene_${String((insMode === "append" ? st.scenes.length : 0) + ci + 1).padStart(2, "0")}`,
                            index: (insMode === "append" ? st.scenes.length : 0) + ci + 1,
                        }));
                        st.scenes = insMode === "append" ? (st.scenes || []).concat(incoming) : incoming;
                        st.mode = "video_movie";
                        if (insMode !== "append") st.s1_direct_i2v_manual_override = false;
                        ezAutoSyncScene01DirectI2V(st);
                        persistState(st);
                        if (vibeDrawer) vibeDrawer.style.display = "none";
                        renderCards();
                        const srcLbl = data.backend_used === "deterministic_fallback"
                            ? _mpBi("structure engine (offline fallback)", "strukturmotor (offline-reserv)")
                            : (data.allan_ballan_pro ? "Allan Ballan PRO" : _mpBi("local Qwen-LLM", "lokal Qwen-LLM"));
                        setStatus(_mpBi(
                            `✨ Done via ${srcLbl}: ${formatSplitSummary(incoming)} (edit freely or run directly!)`,
                            `✨ Klart via ${srcLbl}: ${formatSplitSummary(incoming)} (redigera fritt eller kör direkt!)`
                        ), "#4ade80");
                    } else {
                        setStatus(_mpBi(`⚠️ Could not generate Vibe script: ${(data && data.message) || "Unknown error"}`, `⚠️ Kunde inte skapa Vibe-manus: ${(data && data.message) || "Okänt fel"}`), "#f87171");
                    }
                } catch (err) {
                    setStatus(_mpBi(`⚠️ Vibe-script error: ${err.message || err}`, `⚠️ Vibe-script fel: ${err.message || err}`), "#f87171");
                } finally {
                    vibeApply.disabled = false;
                    vibeApply.textContent = origLabel;
                }
            };
        }

        pasteBtn.onclick = () => {
            const open = pasteDrawer.style.display !== "none";
            pasteDrawer.style.display = open ? "none" : "flex";
            if (!open && vibeDrawer) vibeDrawer.style.display = "none";
        };
        pasteCancel.onclick = () => { pasteDrawer.style.display = "none"; };
        pasteApply.onclick = () => {
            try {
                const st = node._ezMpState || makeDefaultState();
                const rawPaste = String((pasteTa && pasteTa.value) || "").trim();
                if (!rawPaste) {
                    setStatus(_mpBi("⚠️ Paste your script text first before clicking Split into Scene Cards.", "⚠️ Klistra in ditt manus först innan du klickar på Split into Scene Cards."), "#fbbf24");
                    return false;
                }
                const looksHier = new RegExp(EZ_MP_TOP_SCENE_RE.source, "im").test(rawPaste) && new RegExp(EZ_MP_NESTED_SHOT_RE.source, "im").test(rawPaste);
                const effMode = looksHier ? "video_movie" : st.mode;
                const cards = ezSplitTextToSceneCardsLocal(rawPaste, effMode, 10, st.continuity_strategy || "auto_location");
                if (cards.length > 0) {
                    st.scenes = cards;
                    st.master_video_info = null;
                    if (masterBox) masterBox.style.display = "none";
                    if (studioModalCtx && studioModalCtx.masterBox) studioModalCtx.masterBox.style.display = "none";
                    if (looksHier || cards.some(c => Number(c.shot_count || 0) >= 2)) st.mode = "video_movie";
                    st.s1_direct_i2v_manual_override = false;
                    ezAutoSyncScene01DirectI2V(st);
                    persistState(st);
                    if (pasteDrawer) pasteDrawer.style.display = "none";
                    renderCards();
                    setStatus(`✅ Loaded ${formatSplitSummary(cards)} from pasted script.`, "#4ade80");
                    return true;
                }
                setStatus(_mpBi("⚠️ No scene cards could be parsed from the pasted text.", "⚠️ Inga scenkort kunde tolkas från den inklistrade texten."), "#fbbf24");
                return false;
            } catch (err) {
                console.error("[EZ Sequencer] pasteApply error:", err);
                setStatus(_mpBi(`⚠️ Paste split error: ${err.message || err}`, `⚠️ Fel vid uppdelning av manus: ${err.message || err}`), "#f87171");
                return false;
            }
        };

        if (from02Btn) {
            from02Btn.onclick = () => {
                const node02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                    ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
                const raw02 = node02 && Array.isArray(node02.widgets)
                    ? String((node02.widgets.find(w => w && w.name === "user_input") || {}).value || "").trim()
                    : "";
                if (!raw02) {
                    setStatus("⚠️ Node [02] user_input is empty — paste your script in [02] or click Paste Script.", "#fbbf24");
                    return;
                }
                const st = node._ezMpState || makeDefaultState();
                const cards = ezSplitTextToSceneCardsLocal(raw02, "video_movie", 10, st.continuity_strategy || "auto_location");
                if (cards.length > 0) {
                    st.scenes = cards;
                    if (cards.some(c => Number(c.shot_count || 0) >= 2)) st.mode = "video_movie";
                    st.s1_direct_i2v_manual_override = false;
                    ezAutoSyncScene01DirectI2V(st);
                    persistState(st);
                    renderCards();
                    setStatus(`📥 Imported ${formatSplitSummary(cards)} from Node [02].`, "#4ade80");
                }
            };
        }

        exportBtn.onclick = () => {
            const st = node._ezMpState || makeDefaultState();
            const blob = new Blob([JSON.stringify(st, null, 2)], { type: "application/json" });
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = `${st.project_id || "ez_storyboard"}.json`;
            a.click();
            setTimeout(() => URL.revokeObjectURL(a.href), 1500);
        };

        importBtn.onclick = () => {
            const inp = document.createElement("input");
            inp.type = "file";
            inp.accept = ".json,.txt";
            inp.onchange = async () => {
                const f = inp.files && inp.files[0];
                if (!f) return;
                const txt = await f.text();
                const st = node._ezMpState || makeDefaultState();
                if (txt.trim().startsWith("{")) {
                    try {
                        const parsed = JSON.parse(txt);
                        if (Array.isArray(parsed.scenes)) {
                            node._ezMpState = Object.assign(makeDefaultState(), parsed);
                            persistState(node._ezMpState);
                            renderCards();
                            setStatus(`📂 Imported ${node._ezMpState.scenes.length} scenes from ${f.name}`, "#4ade80");
                            return;
                        }
                    } catch (e) {}
                }
                const looksHierFile = new RegExp(EZ_MP_TOP_SCENE_RE.source, "im").test(txt) && new RegExp(EZ_MP_NESTED_SHOT_RE.source, "im").test(txt);
                const cards = ezSplitTextToSceneCardsLocal(txt, looksHierFile ? "video_movie" : st.mode, 10, st.continuity_strategy || "auto_location");
                if (cards.length > 0) {
                    st.scenes = cards;
                    if (looksHierFile || cards.some(c => Number(c.shot_count || 0) >= 2)) st.mode = "video_movie";
                    persistState(st);
                    renderCards();
                    setStatus(`📂 Imported ${formatSplitSummary(cards)} from ${f.name}`, "#4ade80");
                }
            };
            inp.click();
        };

        clearBtn.onclick = () => {
            const st = node._ezMpState || makeDefaultState();
            st.scenes = [];
            st.master_video_info = null;
            masterBox.style.display = "none";
            if (studioModalCtx && studioModalCtx.masterBox) {
                studioModalCtx.masterBox.style.display = "none";
            }
            persistState(st);
            renderCards();
            setStatus("Cleared queue (normal single-prompt mode active).", "#94a3b8");
        };

        stopBtn.onclick = () => {
            EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested = true;
            try { api.interrupt(); } catch (e) {}
            setStatus("⏹ Aborting sequence...", "#f87171");
        };

        stitchBtn.onclick = () => runMasterStitch(node._ezMpState || makeDefaultState());

        runBtn.onclick = async () => {
            const st = node._ezMpState || makeDefaultState();
            const enabledIdxList = (st.scenes || []).map((s, i) => ({ s, i })).filter(x => x.s && x.s.enabled !== false && String(x.s.prompt || "").trim());
            if (enabledIdxList.length === 0) {
                setStatus("⚠️ Add at least 1 scene prompt first.", "#fbbf24");
                return;
            }
            persistState(st);

            // Detect if [14] Switchboard is in Image-Only mode vs Video Active
            let videoEnabledInGraph = (st.mode === "video_movie");
            let switchboardVideoOff = false;
            const node14 = ezFindSiblingNodeByBaseType(node, "EZCinematrixPipelineSwitchboard");
            if (node14 && Array.isArray(node14.widgets)) {
                const wVid = node14.widgets.find(w => w && w.name === "enable_minimax_video_05_08");
                if (wVid && wVid.value === false) {
                    videoEnabledInGraph = false;
                    switchboardVideoOff = true;
                }
            }

            if (st.mode === "video_movie" && switchboardVideoOff) {
                setStatus("⚠️ Switchboard [14] has Video [05]–[08] OFF! Enable enable_minimax_video_05_08 on [14] to render the multi-scene MP4 movie (or switch mode to Image Batch).", "#fbbf24");
                return;
            }

            if (st.mode === "image_batch" && !switchboardVideoOff && node14) {
                setStatus("⚠️ Sequencer is set to Image Batch while Switchboard [14] Video [05]–[08] is ON! Switch Sequencer to '🎬 Long-Film Video' to render a multi-scene MP4 movie, or turn Video OFF on [14] for Image Batch.", "#fbbf24");
                return;
            }

            if (!videoEnabledInGraph || st.mode === "image_batch") {
                // Zero-reload native internal batch inside EZ [02] -> EZ [04]
                const node02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                    ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
                if (node02) {
                    const imgPayload = Object.assign({}, st, { mode: "image_batch", force_active: true });
                    ezSetNodeWidgetValue(node02, "multi_prompt_queue_json", JSON.stringify(imgPayload));
                }
                setStatus(`🚀 Queuing ${enabledIdxList.length} prompts in Zero-Reload Image Batch ([02] ➔ [04])...`, "#38bdf8");
                try {
                    await app.queuePrompt(0, 1);
                } catch (err) {
                    setStatus(`⚠️ Queue error: ${err.message || err}`, "#f87171");
                }
                return;
            }

            // 1-Click Long-Film Sequential Video Runner (fresh context window per scene + checkpoint + FFmpeg Master Stitch)
            if (EZ_MULTI_PROMPT_RUNNER_STATE.running) return;
            EZ_MULTI_PROMPT_RUNNER_STATE.running = true;
            EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested = false;
            syncRunButtonsUi(true);

            // Snapshot original [01], [02] & Idle [17] Timeline guard states to restore cleanly after the full multi-scene movie run
            const snapNode01 = ezFindSiblingNodeByBaseType(node, "EZCinematrixCanvasIngest");
            const snapNode02 = stripEzEditionSuffix(node.type) === "EZCinematrixQwenVLTimelineCompiler"
                ? node : ezFindSiblingNodeByBaseType(node, "EZCinematrixQwenVLTimelineCompiler");
            const snapNode17 = null;
            const orig01Mode = snapNode01 && Array.isArray(snapNode01.widgets) ? ((snapNode01.widgets.find(w => w && w.name === "generation_mode") || {}).value || "") : "";
            const orig01Src = snapNode01 && Array.isArray(snapNode01.widgets) ? ((snapNode01.widgets.find(w => w && w.name === "source_image") || {}).value || "") : "";
            const orig02Prompt = snapNode02 && Array.isArray(snapNode02.widgets) ? ((snapNode02.widgets.find(w => w && w.name === "user_input") || {}).value || "") : "";

            // Idle EZ [17] Auto-Bypass Guard: if [17] is ON in [14] with 0 outgoing connections, bypass it during Run Sequence (~70s/scene saved!)
            let tempIdle17Bypassed = false;
            const orig14Timeline17 = node14 && Array.isArray(node14.widgets)
                ? ((node14.widgets.find(w => w && w.name === "enable_multitrack_timeline_17") || {}).value)
                : undefined;
            const orig14ExecMode = node14 && Array.isArray(node14.widgets)
                ? ((node14.widgets.find(w => w && w.name === "pipeline_execution_mode") || {}).value || "")
                : "";
            const orig14Behav = node14 && Array.isArray(node14.widgets)
                ? ((node14.widgets.find(w => w && w.name === "bypass_behavior") || {}).value || "")
                : "";
            if (snapNode17 && node14 && orig14Timeline17 === true) {
                const hasAnyOutgoing17 = Array.isArray(snapNode17.outputs)
                    && snapNode17.outputs.some(o => o && Array.isArray(o.links) && o.links.length > 0);
                if (!hasAnyOutgoing17) {
                    const wBehav14 = node14.widgets && node14.widgets.find(w => w && w.name === "bypass_behavior");
                    if (wBehav14 && wBehav14.options && Array.isArray(wBehav14.options.values)) {
                        const bypassOpt = wBehav14.options.values.find(v => /bypass_mode_4|bypass/i.test(String(v)) && !/mute/i.test(String(v)));
                        if (bypassOpt) ezSetNodeWidgetValue(node14, "bypass_behavior", bypassOpt);
                    }
                    const wMode14 = node14.widgets && node14.widgets.find(w => w && w.name === "pipeline_execution_mode");
                    if (wMode14 && wMode14.options && Array.isArray(wMode14.options.values)) {
                        const customOpt = wMode14.options.values.find(v => /custom_manual_switches/i.test(String(v)));
                        if (customOpt) ezSetNodeWidgetValue(node14, "pipeline_execution_mode", customOpt);
                    }
                    ezSetNodeWidgetValue(node14, "enable_multitrack_timeline_17", false);
                    syncEzSwitchboardToGraph(node14);
                    tempIdle17Bypassed = true;
                    setStatus("⚡ Auto-bypassade oansluten EZ [17] Multitrack Timeline (~70s/scen sparad).", "#38bdf8");
                }
            }

            let prevStagedInput = "";
            let scene1AnchorInput = "";
            const heroCharInput = ezResolveSlot1HeroCharacterImage();
            const n12RunInfo = ezInspectNode12AudioMode();
            const isMasterStitchRun = (!n12RunInfo.isVocalLipsync) && (String(st.bgm_routing_mode || "master_stitch").toLowerCase() !== "live_ez12_per_scene");
            const preResolvedMasterBgm = isMasterStitchRun ? await ezPreResolveNode12BgmForMasterStitch(st) : "";
            const bgmRunState = { lastLoop: "", offsetSec: 0.0, masterBgmPath: preResolvedMasterBgm };
            try {
                for (let k = 0; k < enabledIdxList.length; k++) {
                    if (EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested) break;
                    const { i } = enabledIdxList[k];
                    prevStagedInput = await executeSingleVideoScenePass(st, i, prevStagedInput, scene1AnchorInput, heroCharInput, bgmRunState);
                    if (k === 0 && prevStagedInput) scene1AnchorInput = prevStagedInput;
                }
                if (!EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested) {
                    await runMasterStitch(st, preResolvedMasterBgm);
                } else {
                    setStatus("⏹ Sequence stopped. Completed scenes are saved on disk — click Stitch Master MP4 anytime.", "#fbbf24");
                }
            } catch (err) {
                setStatus(`⚠️ Sequence error: ${err.message || err}`, "#f87171");
            } finally {
                if (tempIdle17Bypassed && node14 && Array.isArray(node14.widgets)) {
                    if (orig14Behav) ezSetNodeWidgetValue(node14, "bypass_behavior", orig14Behav);
                    if (orig14ExecMode) ezSetNodeWidgetValue(node14, "pipeline_execution_mode", orig14ExecMode);
                    ezSetNodeWidgetValue(node14, "enable_multitrack_timeline_17", true);
                    syncEzSwitchboardToGraph(node14);
                }
                if (snapNode01 && orig01Mode) ezSetNodeWidgetValue(snapNode01, "generation_mode", orig01Mode);
                if (snapNode01 && orig01Src) ezSetNodeWidgetValue(snapNode01, "source_image", orig01Src);
                if (snapNode02 && orig02Prompt) ezSetNodeWidgetValue(snapNode02, "user_input", orig02Prompt);
                EZ_MULTI_PROMPT_RUNNER_STATE.running = false;
                EZ_MULTI_PROMPT_RUNNER_STATE.abortRequested = false;
                syncRunButtonsUi(false);
            }
        };

        node._ezRefreshMultiPromptLocale = updateHeaderLocaleAndBadge;
        node._ezRefreshMultiPromptCards = renderCards;
    } else {
        node._ezMpState = loadStateFromWidget();
        if (typeof node._ezRefreshMultiPromptCards === "function") node._ezRefreshMultiPromptCards();
    }
    if (typeof node._ezRefreshMultiPromptLocale === "function") node._ezRefreshMultiPromptLocale();
}

