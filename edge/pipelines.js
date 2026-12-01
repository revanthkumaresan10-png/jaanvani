/**
 * Dedicated Language Pipelines & Civic Brain for Cloudflare Pages Edge (D1).
 *
 * Isolates each language model (`ta`, `en`, `hi`, `te`, `kn`) with 100% pure
 * native prompts, 5-step guided flow, zero cross-language bleed, and Rs 0 fee notice.
 */

export const PIPELINES = {
  ta: {
    code: "ta",
    name: "Tamil (தமிழ்)",
    ttsVoice: "ta-IN-PallaviNeural",
    sarvamLang: "ta-IN",
    greeting:
      "வணக்கம்! JanVaani-க்கு வரவேற்கிறோம். இது உங்கள் குரல்வழி அரசு சேவை தளம் — படிவங்கள் இல்லை, முற்றிலும் இலவசம் (அரசு கட்டணம்: ரூ 0). உங்கள் பகுதியில் நீங்கள் சந்திக்கும் பிரச்சனை என்ன? தெளிவாக சொல்லுங்கள்.",
    problemPrompt:
      "உங்கள் பகுதியில் நீங்கள் சந்திக்கும் பிரச்சனை என்ன? (உதாரணம்: குடிநீர் வரவில்லை, சாக்கடை அடைப்பு, தெரு விளக்கு எரியவில்லை, சாலை பழுது) தெளிவாக சொல்லுங்கள்.",
    whenPrompt: (dept, cat) =>
      `பிரச்சனை குறிக்கப்பட்டது: ${translateDept("ta", dept)} (${cat || "பொது சேவை"}). இந்தப் பிரச்சனை எத்தனை நாட்களாக அல்லது எவ்வளவு காலமாக உள்ளது? விவரமாகச் சொல்லுங்கள்.`,
    addressPhonePrompt: (ward, dept) =>
      `${ward || "உங்கள் வார்டு"} (${translateDept("ta", dept)}) பதிவு செய்யப்பட்டது. உங்கள் தெரு, அருகிலுள்ள அடையாள இடம் மற்றும் தொடர்புக்கான 10 இலக்க தொலைபேசி எண்ணை சொல்லுங்கள்.`,
    wardPhonePrompt:
      "பிரச்சனை பதிவு செய்யப்பட்டது. உங்கள் வார்டு எண், அருகிலுள்ள அடையாள இடம் மற்றும் தொலைபேசி எண்ணை சொல்லுங்கள்.",
    landmarkPrompt: (ward, dept) =>
      `${ward || "உங்கள் பகுதி"} (${translateDept("ta", dept)}) குறிக்கப்பட்டது. அருகிலுள்ள அடையாள இடம் மற்றும் தொடர்புக்கான தொலைபேசி எண்ணை சொல்லுங்கள்.`,
    evidencePrompt: (dept, ward) =>
      `${ward || "உங்கள் பகுதி"} (${translateDept("ta", dept)}) முகவரி பதிவு செய்யப்பட்டது. ஆதாரமாக புகைப்படம் அல்லது வீடியோ இணைக்கவும் (அல்லது 'தவிர்' என சொல்லவும்).`,
    askTrackingId: "உங்கள் புகார் கண்காணிப்பு எண்ணை (எ.கா: JV-2026-4021) சொல்லுங்கள்.",
    notFound: (tid) => `மன்னிக்கவும், ${tid} புகார் எண் கிடைக்கவில்லை. புகார் எண்ணை சரிபார்க்கவும்.`,
    confirmation: (tid, dept, slaHours, clusterCnt, ward, district) => {
      const clusterNote = clusterCnt >= 2 ? ` (${ward} பகுதியில் ${clusterCnt} புகார்கள் இணைக்கப்பட்டுள்ளன)` : "";
      return `உங்கள் புகார் ${tid} அரசு துறை (${translateDept("ta", dept)}) மற்றும் ${district} மாவட்ட அதிகாரிக்கு அனுப்பப்பட்டது${clusterNote}. அரசு கட்டணம் ரூ 0, தீர்வு காலம்: ${slaHours} மணி நேரம். அதிகாரி சரிபார்த்ததும் உறுதிப்படுத்தவும்.`;
    },
    statusReply: (tid, status, dept, ward, officer) =>
      `புகார் எண் ${tid} (${translateDept("ta", dept)}, ${ward}) தற்போது '${status}' நிலையில் உள்ளது. ஒதுக்கப்பட்ட அதிகாரி: ${officer || "வட்டார அதிகாரி"}.`,
    bribeReply:
      "ரகசிய பாதுகாப்பு முறை இயக்கப்பட்டது: உங்கள் விபரம் சேமிக்கப்படாது. அனைத்து அரசு சேவைக்கும் கட்டணம் ரூ 0. யாருக்கும் லஞ்சம் கொடுக்காதீர்கள். உங்கள் புகார் லஞ்ச ஒழிப்பு பிரிவுக்கு உடனடியாக அனுப்பப்பட்டது.",
    schemeReply: (names) =>
      `உங்களுக்கான அரசு நலத்திட்டங்கள்: ${names.slice(0, 3).join(", ")}. அதிகாரப்பூர்வ விண்ணப்ப கட்டணம் ரூ 0.`,
    ekycReply:
      "இ-கேஒய்சி வழிகாட்டி: உங்கள் ஆதார் மற்றும் வங்கி NPCI கணக்கு இணைப்பில் பெயர் அல்லது கைரேகை பிழை இருக்கலாம். அருகிலுள்ள இ-சேவை மையத்தில் சரிபார்க்கவும். அதிகாரப்பூர்வ கட்டணம் ரூ 0.",
    noAudio: "உங்கள் குரல் தெளிவாகக் கேட்கவில்லை. மைக் பட்டனை அழுத்தி மீண்டும் பேசுங்கள்.",
    depts: {
      "Water Board": "குடிநீர் வடிகால் வாரியம்",
      "Electricity Board": "மின்சார வாரியம்",
      "Municipal Sanitation": "நகராட்சி தூய்மை பணி",
      "Public Works (Roads)": "நெடுஞ்சாலை & சாலை பணி",
      "Food & Civil Supplies": "உணவு & பொது விநியோகம்",
      "Municipal General": "நகராட்சி பொது நிர்வாகம்",
    },
  },
  en: {
    code: "en",
    name: "English (Indian English)",
    ttsVoice: "en-IN-NeerjaNeural",
    sarvamLang: "en-IN",
    greeting:
      "Welcome to JanVaani! Your voice-first civic grievance platform — zero forms, completely free public service (Official Fee: Rs 0). What is the current problem you are facing in your area? Please describe clearly.",
    problemPrompt:
      "What is the current problem you are facing in your area? (e.g. drinking water disruption, drainage overflow, street light broken, road damage) Please describe clearly.",
    whenPrompt: (dept, cat) =>
      `Service sector identified: ${dept || "Municipal General"} (${cat || "Civic Issue"}). How many days or how long has this problem been there? Please explain a little bit briefly.`,
    addressPhonePrompt: (ward, dept) =>
      `${ward || "Ward area"} (${dept || "Municipal General"}) noted. Please state your street address, nearest landmark, and 10-digit contact phone number.`,
    wardPhonePrompt:
      "Issue noted. Please provide your Ward number, nearest landmark, and 10-digit contact phone number.",
    landmarkPrompt: (ward, dept) =>
      `Noted ${ward || "Ward"} for ${dept || "Municipal General"}. Please share the nearest landmark and contact phone number.`,
    evidencePrompt: (dept, ward) =>
      `Address noted (${ward || "Ward"}, ${dept || "Municipal General"}). Final step: please attach photo or video proof for scanning (or say 'Skip') to complete your ticket.`,
    askTrackingId: "Please share your complaint tracking ID, such as JV-2026-4021.",
    notFound: (tid) => `Sorry, I could not find ticket ${tid}. Please check the tracking ID.`,
    confirmation: (tid, dept, slaHours, clusterCnt, ward, district) => {
      const clusterNote = clusterCnt >= 2 ? ` (${clusterCnt} reports clustered in ${ward})` : "";
      return `Your complaint ${tid} has been registered and dispatched to the ${dept} ${district} District Officer${clusterNote}. Official statutory fee is Rs 0 and resolution SLA is ${slaHours} hours. Please confirm once verified by the officer.`;
    },
    statusReply: (tid, status, dept, ward, officer) =>
      `Ticket ${tid} (${dept}, ${ward}) is currently ${status}. Assigned officer: ${officer || "District Grievance Desk"}.`,
    bribeReply:
      "Ephemeral Privacy Mode ON: Your identity is completely shielded. Official civic fee is Rs 0. Do not pay any broker or agent. Your anonymous report has been dispatched to Vigilance.",
    schemeReply: (names) =>
      `You qualify for these welfare schemes: ${names.slice(0, 3).join(", ")}. Official application fee is Rs 0.`,
    ekycReply:
      "e-KYC Diagnostic: Indicates an Aadhaar-Job Card-NPCI mapper mismatch or biometric authentication issue. Visit your nearest CSC center for biometric verification. Official fee: Rs 0.",
    noAudio: "I could not hear any speech clearly. Please tap the mic and speak your request.",
    depts: {},
  },
  hi: {
    code: "hi",
    name: "Hindi (हिन्दी)",
    ttsVoice: "hi-IN-SwaraNeural",
    sarvamLang: "hi-IN",
    greeting:
      "नमस्ते! JanVaani में आपका स्वागत है। यह आपका वॉइस-फर्स्ट नागरिक सेवा पोर्टल है — शून्य फॉर्म, बिल्कुल मुफ्त (सरकारी शुल्क: रु 0)। आपके इलाके में अभी क्या समस्या है? कृपया विस्तार से बताएं।",
    problemPrompt:
      "आपके इलाके में अभी क्या समस्या है? (जैसे: पीने का पानी नहीं आ रहा, नाली जाम, स्ट्रीट लाइट खराब, सड़क टूटी हुई है) कृपया साफ बताएं।",
    whenPrompt: (dept, cat) =>
      `समस्या दर्ज की गई: ${translateDept("hi", dept)} (${cat || "नागरिक सेवा"})। यह समस्या कितने दिनों या कब से है? कृपया थोड़ा विस्तार से बताएं।`,
    addressPhonePrompt: (ward, dept) =>
      `${ward || "वार्ड"} (${translateDept("hi", dept)}) नोट हो गया। कृपया अपना पता, पास का लैंडमार्क और संपर्क फोन नंबर बताएं।`,
    wardPhonePrompt:
      "समस्या नोट हो गई है। कृपया अपना वार्ड नंबर, लैंडमार्क और 10 अंकों का फोन नंबर बताएं।",
    landmarkPrompt: (ward, dept) =>
      `${ward || "वार्ड"} और ${translateDept("hi", dept)} नोट हो गया। बस पास का लैंडमार्क और फोन नंबर बताएं।`,
    evidencePrompt: (dept, ward) =>
      `${ward || "वार्ड"} (${translateDept("hi", dept)}) पता नोट हो गया। सबूत के लिए फोटो या वीडियो जोड़ें (या 'छोड़ें' बोलें)।`,
    askTrackingId: "कृपया अपनी शिकायत ट्रैकिंग आईडी (जैसे: JV-2026-4021) बताएं।",
    notFound: (tid) => `क्षमा करें, शिकायत संख्या ${tid} नहीं मिली। कृपया ट्रैकिंग आईडी जांचें।`,
    confirmation: (tid, dept, slaHours, clusterCnt, ward, district) => {
      const clusterNote = clusterCnt >= 2 ? ` (${ward} में ${clusterCnt} शिकायतें जुड़ी हुई हैं)` : "";
      return `आपकी शिकायत ${tid} सरकारी विभाग (${translateDept("hi", dept)}) और ${district} जिला अधिकारी को भेज दी गई है${clusterNote}। सरकारी शुल्क रु 0 है और निवारण समय सीमा: ${slaHours} घंटे है। अधिकारी के समाधान के बाद पुष्टि करें।`;
    },
    statusReply: (tid, status, dept, ward, officer) =>
      `शिकायत ${tid} (${translateDept("hi", dept)}, ${ward}) वर्तमान में '${status}' स्थिति में है। नियुक्त अधिकारी: ${officer || "वार्ड डेस्क"}।`,
    bribeReply:
      "गोपनीय सुरक्षा मोड सक्रिय: आपकी पहचान सुरक्षित है। प्रत्येक नागरिक सेवा का सरकारी शुल्क रु 0 है। किसी भी दलाल को पैसे न दें; आपकी रिपोर्ट सतर्कता विभाग को भेज दी गई है।",
    schemeReply: (names) =>
      `आपके लिए सरकारी योजनाएं: ${names.slice(0, 3).join(", ")}। आधिकारिक आवेदन शुल्क रु 0 है।`,
    ekycReply:
      "ई-केवाईसी सहायता: आपके आधार और NPCI बैंक खाते के मिलान में समस्या हो सकती है। नजदीकी सीएससी केंद्र पर बायोमेट्रिक जांच कराएं और NPCI सुधार फॉर्म जमा करें। आधिकारिक शुल्क रु 0 है।",
    noAudio: "आपकी आवाज स्पष्ट सुनाई नहीं दी। कृपया माइक दबाकर दोबारा बोलें।",
    depts: {
      "Water Board": "जल बोर्ड",
      "Electricity Board": "विद्युत विभाग",
      "Municipal Sanitation": "नगर निगम स्वच्छता विभाग",
      "Public Works (Roads)": "लोक निर्माण (सड़क विभाग)",
      "Food & Civil Supplies": "खाद्य एवं नागरिक आपूर्ति",
      "Municipal General": "नगर निगम सामान्य प्रशासन",
    },
  },
  te: {
    code: "te",
    name: "Telugu (తెలుగు)",
    ttsVoice: "te-IN-ShrutiNeural",
    sarvamLang: "te-IN",
    greeting:
      "నమస్కారం! JanVaani కి స్వాగతం. ఇది మీ వాయిస్-ఫస్ట్ పౌర సేవా పోర్టల్ — ఫారమ్‌లు లేవు, ఉచిత ప్రజా సేవ (రుసుము: రూ 0). మీ ప్రాంతంలో ప్రస్తుతం మీరు ఎదుర్కొంటున్న సమస్య ఏమిటి? దయచేసి స్పష్టంగా చెప్పండి.",
    problemPrompt:
      "మీ ప్రాంతంలో మీరు ఎదుర్కొంటున్న సమస్య ఏమిటి? (ఉదాహరణ: త్రాగునీరు రాకపోవడం, డ్రైనేజీ సమస్య, వీధి దీపం పనిచేయకపోవడం, రోడ్డు పాడవడం) దయచేసి చెప్పండి.",
    whenPrompt: (dept, cat) =>
      `సమస్య గుర్తించబడింది: ${translateDept("te", dept)} (${cat || "పౌర సేవ"}). ఈ సమస్య ఎన్ని రోజులుగా ఉంది? దయచేసి వివరంగా చెప్పండి.`,
    addressPhonePrompt: (ward, dept) =>
      `${ward || "వార్డు"} (${translateDept("te", dept)}) నమోదైంది. మీ వీధి చిరునామా, దగ్గరలోని ల్యాండ్‌మార్క్ మరియు 10 అంకెల ఫోన్ నంబర్ చెప్పండి.`,
    wardPhonePrompt:
      "సమస్య నమోదైంది. దయచేసి మీ వార్డు నంబర్, ల్యాండ్‌మార్క్ మరియు ఫోన్ నంబర్ చెప్పండి.",
    landmarkPrompt: (ward, dept) =>
      `${ward || "వార్డు"} (${translateDept("te", dept)}) నమోదైంది. దగ్గరలోని ల్యాండ్‌మార్క్ మరియు ఫోన్ నంబర్ చెప్పండి.`,
    evidencePrompt: (dept, ward) =>
      `${ward || "వార్డు"} (${translateDept("te", dept)}) చిరునామా నమోదైంది. ఆధారంగా ఫోటో లేదా వీడియో జత చేయండి (లేదా 'వదిలేయండి' చెప్పండి).`,
    askTrackingId: "దయచేసి మీ ఫిర్యాదు ట్రాకింగ్ ఐడీని (ఉదాహరణ: JV-2026-4021) చెప్పండి.",
    notFound: (tid) => `క్షమించండి, ${tid} ఫిర్యాదు సంఖ్య కనిపించలేదు. దయచేసి ట్రాకింగ్ ఐడీని సరిచూసుకోండి.`,
    confirmation: (tid, dept, slaHours, clusterCnt, ward, district) => {
      const clusterNote = clusterCnt >= 2 ? ` (${ward} లో ${clusterCnt} ఫిర్యాదులు క్లస్టర్ చేయబడ్డాయి)` : "";
      return `మీ ఫిర్యాదు ${tid} ప్రభుత్వ విభాగానికి (${translateDept("te", dept)}) మరియు ${district} జిల్లా అధికారికి పంపబడింది${clusterNote}. ప్రభుత్వ రుసుము రూ 0, పరిష్కార సమయం: ${slaHours} గంటలు. అధికారి పరిష్కరించిన తర్వాత ధృవీకరించండి.`;
    },
    statusReply: (tid, status, dept, ward, officer) =>
      `ఫిర్యాదు ${tid} (${translateDept("te", dept)}, ${ward}) ప్రస్తుతం '${status}' స్థితిలో ఉంది. కేటాయించిన అధికారి: ${officer || "వార్డు డెస్క్"}.`,
    bribeReply:
      "గోప్యతా మోడ్ ఆన్‌లో ఉంది: మీ వివరాలు సురక్షితం. ప్రభుత్వ సేవల రుసుము రూ 0. ఎవరికీ లంచం ఇవ్వకండి; మీ నివేదిక విజిలెన్స్‌కు పంపబడింది.",
    schemeReply: (names) =>
      `మీకు అర్హత ఉన్న ప్రభుత్వ పథకాలు: ${names.slice(0, 3).join(", ")}. దరఖాస్తు రుసుము రూ 0.`,
    ekycReply:
      "ఇ-కేవైసీ సహాయం: మీ ఆధార్ మరియు బ్యాంక్ NPCI సీడింగ్‌లో సమస్య ఉండవచ్చు. సమీప మీసేవా కేంద్రంలో బయోమెట్రిక్ సరిచూసుకోండి. రుసుము రూ 0.",
    noAudio: "మీ మాట స్పష్టంగా వినిపించలేదు. దయచేసి మైక్ నొక్కి మళ్లీ మాట్లాడండి.",
    depts: {
      "Water Board": "నీటి సరఫరా మరియు మురుగునీటి బోర్డు",
      "Electricity Board": "విద్యుత్ శాఖ",
      "Municipal Sanitation": "మున్సిపల్ పారిశుధ్యం",
      "Public Works (Roads)": "రోడ్లు మరియు భవనాల శాఖ",
      "Food & Civil Supplies": "పౌర సరఫరాల శాఖ",
      "Municipal General": "మున్సిపల్ సాధారణ పరిపాలన",
    },
  },
  kn: {
    code: "kn",
    name: "Kannada (ಕನ್ನಡ)",
    ttsVoice: "kn-IN-SapnaNeural",
    sarvamLang: "kn-IN",
    greeting:
      "ನಮಸ್ಕಾರ! JanVaani ಗೆ ಸ್ವಾಗತ. ಇದು ನಿಮ್ಮ ಧ್ವನಿ ಆಧಾರಿತ ನಾಗರಿಕ ಸೇವಾ ಪೋರ್ಟಲ್ — ಯಾವುದೇ ಅರ್ಜಿಗಳಿಲ್ಲ, ಸಂಪೂರ್ಣ ಉಚಿತ (ಶುಲ್ಕ: ರೂ 0). ನಿಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ ನೀವು ಎದುರಿಸುತ್ತಿರುವ ಪ್ರಸ್ತುತ ಸಮಸ್ಯೆ ಏನು? ದಯವಿಟ್ಟು ಸ್ಪಷ್ಟವಾಗಿ ಹೇಳಿ.",
    problemPrompt:
      "ನಿಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ ನೀವು ಎದುರಿಸುತ್ತಿರುವ ಸಮಸ್ಯೆ ಏನು? (ಉದಾಹರಣೆಗೆ: ಕುಡಿಯುವ ನೀರು ಬರುತ್ತಿಲ್ಲ, ಚರಂಡಿ ಸಮಸ್ಯೆ, ಬೀದಿ ದೀಪ ಹಾಳಾಗಿದೆ, ರಸ್ತೆ ಹಾನಿ) ದಯವಿಟ್ಟು ಹೇಳಿ.",
    whenPrompt: (dept, cat) =>
      `ಸಮಸ್ಯೆ ದಾಖಲಾಗಿದೆ: ${translateDept("kn", dept)} (${cat || "ನಾಗರಿಕ ಸೇವೆ"}). ಈ ಸಮಸ್ಯೆ ಎಷ್ಟು ದಿನಗಳಿಂದ ಇದೆ? ದಯವಿಟ್ಟು ಸಂಕ್ಷಿಪ್ತವಾಗಿ ವಿವರ ನೀಡಿ.`,
    addressPhonePrompt: (ward, dept) =>
      `${ward || "ವಾರ್ಡ್"} (${translateDept("kn", dept)}) ದಾಖಲಾಗಿದೆ. ನಿಮ್ಮ ವಿಳಾಸ, ಹತ್ತಿರದ ಗುರುತಿನ ಸ್ಥಳ ಮತ್ತು 10 ಅಂಕಿಯ ಫೋನ್ ಸಂಖ್ಯೆ ಹೇಳಿ.`,
    wardPhonePrompt:
      "ದೂರು ದಾಖಲಾಗಿದೆ. ನಿಮ್ಮ ವಾರ್ಡ್ ಸಂಖ್ಯೆ, ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್ ಮತ್ತು ಫೋನ್ ಸಂಖ್ಯೆ ಹೇಳಿ.",
    landmarkPrompt: (ward, dept) =>
      `${ward || "ವಾರ್ಡ್"} (${translateDept("kn", dept)}) ದಾಖಲಾಗಿದೆ. ಹತ್ತಿರದ ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್ ಮತ್ತು ಫೋನ್ ಸಂಖ್ಯೆ ಹೇಳಿ.`,
    evidencePrompt: (dept, ward) =>
      `${ward || "ವಾರ್ಡ್"} (${translateDept("kn", dept)}) ವಿಳಾಸ ದಾಖಲಾಗಿದೆ. ಸಾಕ್ಷಿಯಾಗಿ ಫೋಟೋ ಅಥವಾ ವೀಡಿಯೋ ಲಗತ್ತಿಸಿ (ಅಥವಾ 'ಬಿಡಿ' ಹೇಳಿ).`,
    askTrackingId: "ದಯವಿಟ್ಟು ನಿಮ್ಮ ದೂರು ಟ್ರ್ಯಾಕಿಂಗ್ ಐಡಿ (ಉದಾಹರಣೆಗೆ: JV-2026-4021) ತಿಳಿಸಿ.",
    notFound: (tid) => `ಕ್ಷಮಿಸಿ, ${tid} ದೂರು ಸಂಖ್ಯೆ ಕಂಡುಬಂದಿಲ್ಲ. ದಯವಿಟ್ಟು ಟ್ರ್ಯಾಕಿಂಗ್ ಐಡಿ ಪರಿಶೀಲಿಸಿ.`,
    confirmation: (tid, dept, slaHours, clusterCnt, ward, district) => {
      const clusterNote = clusterCnt >= 2 ? ` (${ward} ನಲ್ಲಿ ${clusterCnt} ದೂರುಗಳು ದಾಖಲಾಗಿವೆ)` : "";
      return `ನಿಮ್ಮ ದೂರು ${tid} ಸರ್ಕಾರಿ ಇಲಾಖೆಗೆ (${translateDept("kn", dept)}) ಮತ್ತು ${district} ಜಿಲ್ಲಾ ಅಧಿಕಾರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ${clusterNote}. ಸರ್ಕಾರಿ ಶುಲ್ಕ ರೂ 0, ಪರಿಹಾರ ಕಾಲಾವಧಿ: ${slaHours} ಗಂಟೆಗಳು. ಅಧಿಕಾರಿ ಪರಿಶೀಲಿಸಿದ ನಂತರ ದೃಢೀಕರಿಸಿ.`;
    },
    statusReply: (tid, status, dept, ward, officer) =>
      `ದೂರು ${tid} (${translateDept("kn", dept)}, ${ward}) ಪ್ರಸ್ತುತ '${status}' ಸ್ಥಿತಿಯಲ್ಲಿದೆ. ನಿಯೋಜಿತ ಅಧಿಕಾರಿ: ${officer || "ವಾರ್ಡ್ ಡೆಸ್ಕ್"}.`,
    bribeReply:
      "ಗೌಪ್ಯತೆ ರಕ್ಷಣೆ ಸಕ್ರಿಯವಾಗಿದೆ: ನಿಮ್ಮ ಮಾಹಿತಿ ರಹಸ್ಯವಾಗಿರುತ್ತದೆ. ನಾಗರಿಕ ಸೇವೆಗೆ ಶುಲ್ಕ ರೂ 0. ಯಾರಿಗೂ ಲಂಚ ನೀಡಬೇಡಿ; ನಿಮ್ಮ ವರದಿ ವಿಜಿಲೆನ್ಸ್‌ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ.",
    schemeReply: (names) =>
      `ನಿಮಗಾಗಿ ಲಭ್ಯವಿರುವ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು: ${names.slice(0, 3).join(", ")}. ಅಧಿಕೃತ ಅರ್ಜಿ ಶುಲ್ಕ ರೂ 0.`,
    ekycReply:
      "ಇ-ಕೆವೈಸಿ ಮಾರ್ಗದರ್ಶಿ: ನಿಮ್ಮ ಆಧಾರ್ ಮತ್ತು ಬ್ಯಾಂಕ್ NPCI ಖಾತೆ ಜೋಡಣೆಯಲ್ಲಿ ತೊಂದರೆ ಇರಬಹುದು. ಸಮೀಪದ ಗ್ರಾಮ ಒನ್ ಅಥವಾ ಸಿಎಸ್‌ಸಿ ಕೇಂದ್ರದಲ್ಲಿ ಪರಿಶೀಲಿಸಿ. ಶುಲ್ಕ ರೂ 0.",
    noAudio: "ನಿಮ್ಮ ಧ್ವನಿ ಸ್ಪಷ್ಟವಾಗಿ ಕೇಳಿಸಲಿಲ್ಲ. ದಯವಿಟ್ಟು ಮೈಕ್ ಒತ್ತಿ ಮತ್ತೆ ಮಾತನಾಡಿ.",
    depts: {
      "Water Board": "ಜಲ ಮಂಡಳಿ ಮತ್ತು ಒಳಚರಂಡಿ",
      "Electricity Board": "ವಿದ್ಯುತ್ ಸರಬರಾಜು ಇಲಾಖೆ",
      "Municipal Sanitation": "ನಗರ ಸಭೆ ನೈರ್ಮಲ್ಯ ಇಲಾಖೆ",
      "Public Works (Roads)": "ಲೋಕೋಪಯೋಗಿ (ರಸ್ತೆ ಇಲಾಖೆ)",
      "Food & Civil Supplies": "ಆಹಾರ ಮತ್ತು ನಾಗರಿಕ ಸರಬರಾಜು",
      "Municipal General": "ನಗರ ಸಭೆ ಸಾಮಾನ್ಯ ಆಡಳಿತ",
    },
  },
};

export function getPipeline(langCode) {
  const code = String(langCode || "ta").slice(0, 2).toLowerCase();
  return PIPELINES[code] || PIPELINES.ta;
}

export function translateDept(langCode, deptName) {
  const pipe = getPipeline(langCode);
  return (pipe.depts && pipe.depts[deptName]) || deptName || "Municipal General";
}

export function detectLanguage(text, hint = "auto") {
  if (hint && hint !== "auto") {
    const clean = String(hint).slice(0, 2).toLowerCase();
    if (PIPELINES[clean]) return clean;
  }
  for (const ch of String(text || "")) {
    const cp = ch.codePointAt(0);
    if (cp >= 0x0b80 && cp <= 0x0bff) return "ta";
    if (cp >= 0x0c00 && cp <= 0x0c7f) return "te";
    if (cp >= 0x0c80 && cp <= 0x0cff) return "kn";
    if (cp >= 0x0900 && cp <= 0x097f) return "hi";
  }
  const low = String(text || "").toLowerCase();
  const hindiWords = new Set(["paani", "nahi", "mera", "meri", "hai", "hain", "ke", "mein", "ward", "din", "kya", "hua", "bijli", "sadak", "yojana", "paisa", "kripya", "kal", "subah"]);
  if (low.split(/\s+/).some((w) => hindiWords.has(w))) return "hi";
  return "en";
}

export function resolveSelfCorrections(rawText) {
  let cleaned = String(rawText || "").trim();
  const corrections = [];

  const fillerRegex = /\b(?:uh+|umm+|er+|ah+|matlab|yaani|actually|basically|like)\b[,\s]*/gi;
  const fillerClean = cleaned.replace(fillerRegex, " ").replace(/\s{2,}/g, " ").trim();
  if (fillerClean !== cleaned) cleaned = fillerClean;

  const wardCorrRegex = /\b(Ward\s+\d+)\s*,?\s*(?:nahi\s+sorry|sorry|nahi|i\s+mean|actually|illai\s+sorry)\s*,?\s*(Ward\s+\d+)\b/gi;
  cleaned = cleaned.replace(wardCorrRegex, (_, orig, corr) => {
    corrections.push({ original: orig.trim(), corrected: corr.trim(), reason: "self_correction" });
    return corr.trim();
  });

  const genericCorrRegex = /\b([A-Za-z0-9\-]{3,20})\s*,?\s*(?:nahi\s+sorry|sorry|i\s+mean)\s*,?\s*([A-Za-z0-9\-]{3,20})\b/gi;
  cleaned = cleaned.replace(genericCorrRegex, (full, orig, corr) => {
    if (/^ward$/i.test(orig)) return full;
    corrections.push({ original: orig.trim(), corrected: corr.trim(), reason: "self_correction" });
    return corr.trim();
  });

  return { cleaned: cleaned.replace(/\s{2,}/g, " ").trim(), corrections };
}

function isPhotoHintOnly(text) {
  const low = String(text || "").toLowerCase();
  return low.includes("uploaded photo") || low.includes("attached photo") || low.includes("evidence");
}

export function extractSlotsDeterministic(cleanedText, existing = {}) {
  const slots = { ...existing };
  const low = String(cleanedText || "").toLowerCase();

  // Tracking ID
  const tidMatch = cleanedText.match(/\bJV-\d{4}-\d{3,6}\b/i);
  if (tidMatch) slots.tracking_id = tidMatch[0].toUpperCase();

  // Phone
  const phoneMatch = cleanedText.match(/(?:(?:\+?91|0)[-\s]?)?([6-9]\d{9})\b/);
  if (phoneMatch) slots.phone = phoneMatch[1];

  // Intent
  let intent = "grievance";
  if (["ekyc", "e-kyc", "abps", "npci", "fingerprint", "aadhaar", "job card", "seeding"].some((k) => low.includes(k))) {
    intent = "ekyc_medic";
  } else if (["bribe", "rishwat", "paise maange", "dalaal", "commission", "agent demanded", "லஞ்சம்"].some((k) => low.includes(k))) {
    intent = "bribe_report";
  } else if (
    ["status", "kya hua", "track", "kab tak", "நிலவரம்", "స్థితి", "ಸ್ಥಿತಿ", "स्थिति"].some((k) => low.includes(k)) ||
    (slots.tracking_id && !["paani", "water", "light", "kachra", "transformer", "குடிநீர்", "நீர்", "నీరు", "ನೀರು"].some((k) => low.includes(k)))
  ) {
    intent = "status_check";
  } else if (["scheme", "yojana", "kisan", "pension", "ration", "ayushman", "eligible", "milegi", "நலத்திட்ட", "పథక", "ಯೋಜನೆ"].some((k) => low.includes(k))) {
    intent = "scheme_match";
  }

  // District
  for (const d of ["Coimbatore", "Chennai", "Madurai", "Salem", "Tiruchirappalli", "Tirunelveli", "Erode", "Vellore", "Thanjavur", "Kanchipuram", "Bengaluru", "Bangalore", "Delhi"]) {
    if (new RegExp(`\\b${d}\\b`, "i").test(cleanedText)) {
      slots.district = d.toLowerCase() === "bangalore" ? "Bengaluru" : d;
      break;
    }
  }

  // Ward
  const wardMatch = cleanedText.match(/(?:ward|வார்டு|वार्ड|వార్డు|ವಾರ್ಡ್)\s*(?:number|no\.?|எண்|संख्या|నంబర్)?\s*(\d+)/i);
  if (wardMatch) slots.ward = `Ward ${wardMatch[1]}`;

  // Landmark
  if (!slots.landmark) {
    const landmarkPatterns = [
      { re: /(?:near|opposite|opp|behind|at|on|ke paas|ke samne|pakkam)\s+([A-Za-z0-9\s]{3,40})/i, isSuffix: false },
      { re: /([^\n,.]{3,40}?)\s+(?:அதன்\s+அருகில்|அருகில்|பக்கம்|அருகே|எதிரில்|దగ్గర|ఎదురుగా|ಹತ್ತಿರ|ಬಳಿ|ಎದುರು|ke paas|के पास|के सामने)/i, isSuffix: false },
      { re: /([A-Za-z0-9\s]{3,35})\s+(?:school|hospital|temple|mandir|stand|tank|market|campus|college|road|street|salai|cross|circle|colony|nagar)/i, isSuffix: true },
    ];
    for (const { re, isSuffix } of landmarkPatterns) {
      const m = cleanedText.match(re);
      if (m) {
        let cand = (isSuffix ? m[0] : m[1]).replace(/^[,\s.]+|[,\s.]+$/g, "");
        cand = cand.replace(/(?:ward|வார்டு|वार्ड|వార్డు|ವಾರ್ಡ್)\s*\d+/gi, "").replace(/^[,\s.]+|[,\s.]+$/g, "");
        cand = cand.replace(/(?:(?:\+?91|0)?[-\s]?)?[6-9]\d{9}/g, "").replace(/^[,\s.]+|[,\s.]+$/g, "");
        cand = cand.replace(/\b(?:causing|leading|with|and|phone|போன்|फोन|ఫోన్|ಫೋನ್)\b.*$/i, "").replace(/^[,\s.]+|[,\s.]+$/g, "");
        if (cand.length >= 3) {
          slots.landmark = cand;
          break;
        }
      }
    }
    if (!slots.landmark && slots.ward && slots.department && cleanedText.split(/\s+/).length <= 8) {
      const cand = cleanedText.replace(/(?:(?:\+?91|0)?[-\s]?)?[6-9]\d{9}/g, "").replace(/^[,\s.]+|[,\s.]+$/g, "");
      if (cand.length >= 3 && !["paani", "water", "light", "pipe", "wire", "spark", "kachra", "garbage", "status", "scheme", "din", "days"].some((k) => cand.toLowerCase().includes(k))) {
        slots.landmark = cand;
      }
    }
  }

  // Department & Category
  if (["paani", "water", "pipe", "tanki", "drain", "sewer", "nala", "thanni", "குடிநீ", "தண்ணீ", "சாக்கடை", "నీరు", "నీటి", "త్రాగునీ", "మురుగునీ", "ನೀರು", "ನೀರಿನ", "ಕುಡಿಯುವ ನೀರಿನ", "ಚರಂಡಿ", "ಪೈಪ್", "पानी", "नाली"].some((k) => low.includes(k))) {
    slots.department = "Water Board";
    slots.category = ["pipe", "phat", "toot", "leak", "ஒடை", "உடை", "పగిలి", "ಒಡೆ", "ಪೈಪ್"].some((k) => low.includes(k)) ? "Pipeline Burst" : "Water Supply";
  } else if (["transformer", "spark", "current", "wire", "bijli", "electricity", "light", "pole", "khamba", "மின்சார", "மின்மாற்றி", "தெரு விளக்", "மின் கம்ப", "విద్యుత్", "వీధి దీప", "దీపాలు", "ట్రాన్స్", "ವಿದ್ಯುತ್", "ಬೀದಿ ದೀಪ", "ಟ್ರಾನ್ಸ್", "बिजली", "लाइट", "ट्रांसफॉर्मर"].some((k) => low.includes(k))) {
    slots.department = "Electricity Board";
    slots.category = ["spark", "wire", "current", "khamba", "கம்பி", "தீப்பொறி", "కిಡಿ", "చింగారి", "నిప్పురవ్వ"].some((k) => low.includes(k)) ? "Transformer Hazard" : "Streetlight Outage";
  } else if (["kachra", "garbage", "waste", "safai", "toilet", "sanitation", "குப்பை", "தூய்மை", "చెత్త", "పారిశుధ్యం", "ಕಸ", "ನೈರ್ಮಲ್ಯ", "कचरा"].some((k) => low.includes(k))) {
    slots.department = "Municipal Sanitation";
    slots.category = "Waste Collection";
  } else if (["road", "pothole", "gaddha", "sadak", "சாலை", "பள்ளம்", "குழி", "ரோடு", "రోడ్డు", "గుంతలు", "గుంత", "ರಸ್ತೆ", "ಗುಂಡಿ", "सड़क", "गड्ढा"].some((k) => low.includes(k))) {
    slots.department = "Public Works (Roads)";
    slots.category = "Road Damage";
  } else if (["ration", "pds", "dealer", "grain", "ரேஷன்", "ரேசன்", "రేషన్", "ರೇಷನ್", "राशन"].some((k) => low.includes(k))) {
    slots.department = "Food & Civil Supplies";
    slots.category = "Ration / PDS";
  } else if (!slots.department) {
    const greetings = new Set(["hi", "hello", "hey", "vanakkam", "namaste", "namaskaram", "ok", "yes", "no", "வணக்கம்", "நமஸ்காரம்", "నమస్కారం", "ನಮಸ್ಕಾರ", "नमस्ते"]);
    if (cleanedText.split(/\s+/).length >= 3 && !greetings.has(low.replace(/[.!?]+$/g, "").trim())) {
      slots.department = "Municipal General";
      slots.category = "Civic Grievance";
    }
  }

  // Urgency
  if (["spark", "live wire", "current", "shock", "4 din", "4 days", "burst", "phat", "flood", "emergency", "தீப்பொறி", "కిಡಿ", "నిప్పురవ్వ", "चिंगारी"].some((k) => low.includes(k))) {
    slots.urgency = "CRITICAL";
  } else if (["outage", "nahi aa raha", "broken", "band hai", "5 din", "வரவில்லை", "எரியவில்லை", "బంద్"].some((k) => low.includes(k))) {
    slots.urgency = "HIGH";
  } else if (!slots.urgency) {
    slots.urgency = "MEDIUM";
  }

  if (!slots.summary) slots.summary = cleanedText.slice(0, 180);

  // Duration / when_occurred
  const whenMatch = cleanedText.match(/(\d+\s*(?:days?|hours?|hrs?|weeks?|din|ghante|hafte|நாட்கள்|நாட்களாக|நாள்|வாரமாக|மணி|రోజులు|రోజులుగా|వారంగా|ದಿನ|ದಿನಗಳಿಂದ|ವಾರದಿಂದ|दिनों|दिन|हफ्ते)|yesterday|today|this morning|last night|kal|aaj|subah|நேற்று|இன்று|காலை|இரவு|నిన్న|ఈరోజు|నిన్నటి|ನಿನ್ನೆ|ಈಗ|कल|आज)/i);
  if (whenMatch) {
    slots.when_occurred = whenMatch[0].trim();
  } else if (existing.department && !existing.when_occurred && !isPhotoHintOnly(cleanedText)) {
    if (cleanedText.split(/\s+/).length <= 20 && !/(?:ward|வார்டு|वार्ड|వార్డు|ವಾರ್ಡ್)\s*\d+/i.test(cleanedText)) {
      slots.when_occurred = cleanedText.slice(0, 120);
    }
  }

  const engTranslation = `${slots.category || "Civic Grievance"} in ${slots.ward || "unspecified ward"}${slots.landmark ? ` near ${slots.landmark}` : ""} — ${cleanedText}`;
  return { intent, slots, engTranslation };
}
