const HINGLISH_MARKERS = new Set([
  "aaj", "abhi", "acha", "achha", "aapka", "apka", "aur", "batao", "bataiye", "hai", "hain", "hoga", "hogi",
  "kya", "ka", "ki", "ke", "kab", "kaise", "kyu", "kyun", "mera", "meri", "mere", "mujhe",
  "shadi", "shaadi", "swabhav", "vivah",
]);

const HINDI_WORDS: Record<string, string> = {
  aries: "मेष", taurus: "वृषभ", gemini: "मिथुन", cancer: "कर्क", leo: "सिंह", virgo: "कन्या", libra: "तुला", scorpio: "वृश्चिक", sagittarius: "धनु", capricorn: "मकर", aquarius: "कुंभ", pisces: "मीन",
  sun: "सूर्य", moon: "चंद्र", mars: "मंगल", mercury: "बुध", jupiter: "गुरु", venus: "शुक्र", saturn: "शनि", rahu: "राहु", ketu: "केतु",
  ascendant: "लग्न", house: "भाव", houses: "भाव", lord: "स्वामी", lords: "स्वामी", kundli: "कुंडली", nakshatra: "नक्षत्र", dasha: "दशा", antardasha: "अंतरदशा", gochar: "गोचर", transit: "गोचर",
  marriage: "विवाह", love: "प्रेम", relationship: "रिश्ता", relationships: "रिश्ते", partner: "जीवनसाथी", family: "परिवार",
  career: "करियर", business: "व्यवसाय", job: "नौकरी", work: "काम", new: "नया", change: "बदलाव", changes: "बदलाव", plan: "योजना", planning: "योजना",
  finance: "वित्त", financial: "वित्तीय", money: "धन", wealth: "धन", savings: "बचत", stability: "स्थिरता", professional: "पेशेवर", profession: "पेशा",
  personality: "व्यक्तित्व", balance: "संतुलन", harmony: "सामंजस्य", support: "सहयोग", communication: "संवाद", success: "सफलता", opportunity: "अवसर", focus: "ध्यान", future: "भविष्य", decision: "निर्णय", decisions: "निर्णय", current: "वर्तमान", positive: "सकारात्मक", negative: "नकारात्मक", energy: "ऊर्जा", growth: "विकास", health: "स्वास्थ्य", education: "शिक्षा", home: "घर", self: "स्वयं", life: "जीवन",
  and: "और", or: "या", with: "के साथ", for: "के लिए", in: "में", on: "पर", of: "का", to: "को", the: "",
};

const WORD_PATTERN = new RegExp(`\\b(${Object.keys(HINDI_WORDS).sort((a, b) => b.length - a.length).join("|")})\\b`, "gi");
const LATIN_WORD_PATTERN = /[A-Za-z]+/g;
const LETTER_NAMES: Record<string, string> = {
  a: "ए", b: "बी", c: "सी", d: "डी", e: "ई", f: "एफ", g: "जी", h: "एच", i: "आई", j: "जे", k: "के", l: "एल", m: "एम", n: "एन", o: "ओ", p: "पी", q: "क्यू", r: "आर", s: "एस", t: "टी", u: "यू", v: "वी", w: "डब्ल्यू", x: "एक्स", y: "वाय", z: "ज़ेड",
};

export function shouldUseHindiReply(question: string): boolean {
  if (/[\u0900-\u097f]/.test(question)) return true;
  return question.toLowerCase().match(/[a-z]+/g)?.some((word) => HINGLISH_MARKERS.has(word)) || false;
}

export function normaliseHindiChatReply(text: string): string {
  // TIMING is a private rendering marker, not visitor-facing Latin text. Keep
  // it intact so the reply formatter can turn the complete sentence purple.
  return text.split(/(\[\[(?:TIMING|टीआईएमआईएनजी)\s*:{1,2}[\s\S]*?\]\])/g).map((part) => {
    if (/^\[\[(?:TIMING|टीआईएमआईएनजी)\s*:{1,2}/.test(part) && part.endsWith("]]")) return part;
    const translated = part.replace(WORD_PATTERN, (word) => HINDI_WORDS[word.toLowerCase()]);
    return translated.replace(LATIN_WORD_PATTERN, (word) => [...word.toLowerCase()].map((letter) => LETTER_NAMES[letter]).join(""));
  }).join("");
}
