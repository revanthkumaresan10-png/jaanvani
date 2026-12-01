"""Language-specific conversational pipelines for JanVaani.

Provides dedicated, isolated pipelines for each supported language:
- Tamil (ta)
- English (en)
- Hindi (hi)
- Telugu (te)
- Kannada (kn)

Guarantees 100% linguistic purity without mixing languages, covering:
1. Onboarding greeting
2. Problem comprehension & duration inquiry
3. Duration capture & address/phone inquiry
4. Location & phone number validation
5. Official ticket confirmation (Rs 0 fee, 72h SLA, Officer dispatch)
"""

from abc import ABC, abstractmethod
import re


class BaseLanguagePipeline(ABC):
    """Abstract base class for all language-specific civic voice pipelines."""

    def __init__(self, lang_code: str, lang_name: str, tts_voice: str):
        self.lang_code = lang_code
        self.lang_name = lang_name
        self.tts_voice = tts_voice

    @abstractmethod
    def get_greeting(self) -> str:
        """Step 1: Onboarding greeting in pure native language."""
        pass

    @abstractmethod
    def get_problem_prompt(self) -> str:
        """Step 2: Prompt asking for current problem description."""
        pass

    @abstractmethod
    def get_when_prompt(self, dept: str | None, cat: str | None) -> str:
        """Step 3: Prompt inquiring how long the problem has been there (Duration)."""
        pass

    @abstractmethod
    def get_address_and_phone_prompt(self, ward: str | None, dept: str | None) -> str:
        """Step 4: Prompt asking for street/landmark address and 10-digit mobile phone."""
        pass

    @abstractmethod
    def get_ward_and_phone_prompt(self) -> str:
        """Fallback prompt asking for ward, landmark and phone number."""
        pass

    @abstractmethod
    def get_landmark_prompt(self, ward: str | None, dept: str | None) -> str:
        """Prompt when ward is known, asking for landmark and phone."""
        pass

    @abstractmethod
    def get_evidence_prompt(self, dept: str | None, ward: str | None) -> str:
        """Prompt asking for photo/video evidence or skip."""
        pass

    @abstractmethod
    def get_ask_tracking_id(self) -> str:
        """Prompt asking user for tracking ID."""
        pass

    @abstractmethod
    def get_ticket_not_found(self, tracking_id: str) -> str:
        """Reply when tracking ID is not found."""
        pass

    @abstractmethod
    def get_ticket_confirmation(
        self,
        tracking_id: str,
        dept: str,
        ward: str,
        district: str,
        sla_hours: int,
        cluster_cnt: int = 1,
    ) -> str:
        """Step 5: Official ticket confirmation with Rs 0 fee and SLA dispatch."""
        pass

    @abstractmethod
    def get_status_reply(
        self,
        tracking_id: str,
        status: str,
        dept: str,
        ward: str,
        assigned_officer: str | None,
    ) -> str:
        """Status check reply in pure native language."""
        pass

    @abstractmethod
    def get_bribe_alert_reply(self) -> str:
        """Vigilance bribe alert response in pure native language."""
        pass

    @abstractmethod
    def get_scheme_reply(self, scheme_names: list[str]) -> str:
        """Welfare scheme response in pure native language."""
        pass

    @abstractmethod
    def get_ekyc_reply(self) -> str:
        """e-KYC medic guidance in pure native language."""
        pass

    @abstractmethod
    def translate_department(self, dept_name: str) -> str:
        """Translate English department name to native language."""
        pass

    def extract_when(self, text: str) -> str | None:
        """Extract duration / when occurred from text."""
        m = re.search(
            r"\b(\d+\s*(?:days?|hours?|hrs?|weeks?|din|ghante|hafte|நாட்கள்|நாட்களாக|நாள்|மணி|రోజులు|ದಿನ)|yesterday|today|this morning|last night|kal|aaj|subah|நேற்று|இன்று|காலை|இரவு|నిన్న|ఈరోజు)\b",
            text,
            re.IGNORECASE,
        )
        return m.group(0).strip() if m else None

    def extract_ward(self, text: str) -> str | None:
        """Extract ward number from text."""
        m = re.search(
            r"\b(?:ward|வார்டு|வार्ड|వార్డు|ವಾರ್ಡ್)\s*(?:number|no\.?|எண்|संख्या|నంబర్)?\s*(\d+)\b",
            text,
            re.IGNORECASE,
        )
        return f"Ward {m.group(1)}" if m else None

    def extract_phone(self, text: str) -> str | None:
        """Extract 10-digit Indian mobile number."""
        m = re.search(r"\b(?:(?:\+?91|0)?[-\s]?)?([6-9]\d{9})\b", text)
        return m.group(1) if m else None


# =====================================================================
# 1. TAMIL PIPELINE (தமிழ்)
# =====================================================================
class TamilPipeline(BaseLanguagePipeline):
    def __init__(self):
        super().__init__(lang_code="ta", lang_name="Tamil (தமிழ்)", tts_voice="ta-IN-PallaviNeural")

    def get_greeting(self) -> str:
        return (
            "வணக்கம்! JanVaani-க்கு வரவேற்கிறோம். இது உங்கள் குரல்வழி அரசு சேவை தளம் — "
            "படிவங்கள் இல்லை, முற்றிலும் இலவசம் (அரசு கட்டணம்: ரூ 0). உங்கள் பகுதியில் நீங்கள் சந்திக்கும் "
            "பிரச்சனை என்ன? தெளிவாக சொல்லுங்கள்."
        )

    def get_problem_prompt(self) -> str:
        return (
            "உங்கள் பகுதியில் நீங்கள் சந்திக்கும் பிரச்சனை என்ன? "
            "(உதாரணம்: குடிநீர் வரவில்லை, சாக்கடை அடைப்பு, தெரு விளக்கு எரியவில்லை, சாலை பழுது) தெளிவாக சொல்லுங்கள்."
        )

    def get_when_prompt(self, dept: str | None, cat: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        return f"பிரச்சனை குறிக்கப்பட்டது: {d_name} ({cat or 'பொது சேவை'}). இந்தப் பிரச்சனை எத்தனை நாட்களாக அல்லது எவ்வளவு காலமாக உள்ளது? விவரமாகச் சொல்லுங்கள்."

    def get_address_and_phone_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "உங்கள் வார்டு"
        return f"{w_text} ({d_name}) பதிவு செய்யப்பட்டது. உங்கள் தெரு, அருகிலுள்ள அடையாள இடம் மற்றும் தொடர்புக்கான 10 இலக்க தொலைபேசி எண்ணை சொல்லுங்கள்."

    def get_ward_and_phone_prompt(self) -> str:
        return "பிரச்சனை பதிவு செய்யப்பட்டது. உங்கள் வார்டு எண், அருகிலுள்ள அடையாள இடம் மற்றும் தொலைபேசி எண்ணை சொல்லுங்கள்."

    def get_landmark_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "உங்கள் பகுதி"
        return f"{w_text} ({d_name}) குறிக்கப்பட்டது. அருகிலுள்ள அடையாள இடம் மற்றும் தொடர்புக்கான தொலைபேசி எண்ணை சொல்லுங்கள்."

    def get_evidence_prompt(self, dept: str | None, ward: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "உங்கள் பகுதி"
        return f"{w_text} ({d_name}) முகவரி பதிவு செய்யப்பட்டது. ஆதாரமாக புகைப்படம் அல்லது வீடியோ இணைக்கவும் (அல்லது 'தவிர்' என சொல்லவும்)."

    def get_ask_tracking_id(self) -> str:
        return "உங்கள் புகார் கண்காணிப்பு எண்ணை (எ.கா: JV-2026-4021) சொல்லுங்கள்."

    def get_ticket_not_found(self, tracking_id: str) -> str:
        return f"மன்னிக்கவும், {tracking_id} புகார் எண் கிடைக்கவில்லை. புகார் எண்ணை சரிபார்க்கவும்."

    def get_ticket_confirmation(
        self,
        tracking_id: str,
        dept: str,
        sla_hours: int = 72,
        cluster_cnt: int = 1,
        ward: str = "Ward",
        district: str = "Coimbatore",
    ) -> str:
        cluster_note = f" ({ward} பகுதியில் {cluster_cnt} புகார்கள் இணைக்கப்பட்டுள்ளன)" if cluster_cnt >= 2 else ""
        d_name = self.translate_department(dept)
        return (
            f"உங்கள் புகார் {tracking_id} அரசு துறை ({d_name}) மற்றும் {district} மாவட்ட அதிகாரிக்கு "
            f"அனுப்பப்பட்டது{cluster_note}. அரசு கட்டணம் ரூ 0, தீர்வு காலம்: {sla_hours} மணி நேரம். "
            f"அதிகாரி சரிபார்த்ததும் உறுதிப்படுத்தவும்."
        )

    def get_status_reply(
        self,
        tracking_id: str,
        status: str,
        dept: str,
        ward: str,
        assigned_officer: str | None,
    ) -> str:
        d_name = self.translate_department(dept)
        off_text = assigned_officer or "வட்டார அதிகாரி"
        return f"புகார் எண் {tracking_id} ({d_name}, {ward}) தற்போது '{status}' நிலையில் உள்ளது. ஒதுக்கப்பட்ட அதிகாரி: {off_text}."

    def get_bribe_alert_reply(self) -> str:
        return (
            "ரகசிய பாதுகாப்பு முறை இயக்கப்பட்டது: உங்கள் விபரம் சேமிக்கப்படாது. "
            "அனைத்து அரசு சேவைக்கும் கட்டணம் ரூ 0. யாருக்கும் லஞ்சம் கொடுக்காதீர்கள். "
            "உங்கள் புகார் லஞ்ச ஒழிப்பு பிரிவுக்கு உடனடியாக அனுப்பப்பட்டது."
        )

    def get_scheme_reply(self, scheme_names: list[str]) -> str:
        names = ", ".join(scheme_names[:3])
        return f"உங்களுக்கான அரசு நலத்திட்டங்கள்: {names}. அதிகாரப்பூர்வ விண்ணப்ப கட்டணம் ரூ 0."

    def get_ekyc_reply(self) -> str:
        return (
            "இ-கேஒய்சி வழிகாட்டி: உங்கள் ஆதார் மற்றும் வங்கி NPCI கணக்கு இணைப்பில் பெயர் அல்லது கைரேகை பிழை இருக்கலாம். "
            "அருகிலுள்ள இ-சேவை மையத்தில் சரிபார்க்கவும். அதிகாரப்பூர்வ கட்டணம் ரூ 0."
        )

    def translate_department(self, dept_name: str) -> str:
        translations = {
            "Water Board": "குடிநீர் வடிகால் வாரியம்",
            "Electricity Board": "மின்சார வாரியம்",
            "Municipal Sanitation": "நகராட்சி தூய்மை பணி",
            "Public Works (Roads)": "நெடுஞ்சாலை & சாலை பணி",
            "Food & Civil Supplies": "உணவு & பொது விநியோகம்",
            "Municipal General": "நகராட்சி பொது நிர்வாகம்",
        }
        return translations.get(dept_name, dept_name)


# =====================================================================
# 2. ENGLISH PIPELINE (Indian English)
# =====================================================================
class EnglishPipeline(BaseLanguagePipeline):
    def __init__(self):
        super().__init__(lang_code="en", lang_name="English (Indian English)", tts_voice="en-IN-NeerjaNeural")

    def get_greeting(self) -> str:
        return (
            "Welcome to JanVaani! Your voice-first civic grievance platform — "
            "zero forms, completely free public service (Official Fee: Rs 0). "
            "What is the current problem you are facing in your area? Please describe clearly."
        )

    def get_problem_prompt(self) -> str:
        return (
            "What is the current problem you are facing in your area? "
            "(e.g. drinking water disruption, drainage overflow, street light broken, road damage) Please describe clearly."
        )

    def get_when_prompt(self, dept: str | None, cat: str | None) -> str:
        return f"Service sector identified: {dept or 'Municipal General'} ({cat or 'Civic Issue'}). How many days or how long has this problem been there? Please explain a little bit briefly."

    def get_address_and_phone_prompt(self, ward: str | None, dept: str | None) -> str:
        w_text = ward or "Ward area"
        return f"{w_text} ({dept or 'Municipal General'}) noted. Please state your street address, nearest landmark, and 10-digit contact phone number."

    def get_ward_and_phone_prompt(self) -> str:
        return "Issue noted. Please provide your Ward number, nearest landmark, and 10-digit contact phone number."

    def get_landmark_prompt(self, ward: str | None, dept: str | None) -> str:
        return f"Noted {ward or 'Ward'} for {dept or 'Municipal General'}. Please share the nearest landmark and contact phone number."

    def get_evidence_prompt(self, dept: str | None, ward: str | None) -> str:
        return f"Address noted ({ward or 'Ward'}, {dept or 'Municipal General'}). Final step: please attach photo or video proof for scanning (or say 'Skip') to complete your ticket."

    def get_ask_tracking_id(self) -> str:
        return "Please share your complaint tracking ID, such as JV-2026-4021."

    def get_ticket_not_found(self, tracking_id: str) -> str:
        return f"Sorry, I could not find ticket {tracking_id}. Please check the tracking ID."

    def get_ticket_confirmation(
        self,
        tracking_id: str,
        dept: str,
        sla_hours: int = 72,
        cluster_cnt: int = 1,
        ward: str = "Ward",
        district: str = "Coimbatore",
    ) -> str:
        cluster_note = f" ({cluster_cnt} reports clustered in {ward})" if cluster_cnt >= 2 else ""
        return (
            f"Your complaint {tracking_id} has been registered and dispatched to the {dept} {district} District Officer{cluster_note}. "
            f"Official statutory fee is Rs 0 and resolution SLA is {sla_hours} hours. Please confirm once verified by the officer."
        )

    def get_status_reply(
        self,
        tracking_id: str,
        status: str,
        dept: str,
        ward: str,
        assigned_officer: str | None,
    ) -> str:
        off_text = assigned_officer or "District Grievance Desk"
        return f"Ticket {tracking_id} ({dept}, {ward}) is currently {status}. Assigned officer: {off_text}."

    def get_bribe_alert_reply(self) -> str:
        return (
            "Ephemeral Privacy Mode ON: Your identity is completely shielded. "
            "Official civic fee is Rs 0. Do not pay any broker or agent. Your anonymous report has been dispatched to Vigilance."
        )

    def get_scheme_reply(self, scheme_names: list[str]) -> str:
        names = ", ".join(scheme_names[:3])
        return f"You qualify for these welfare schemes: {names}. Official application fee is Rs 0."

    def get_ekyc_reply(self) -> str:
        return (
            "e-KYC Diagnostic: Indicates an Aadhaar-Job Card-NPCI mapper mismatch or biometric authentication issue. "
            "Visit your nearest CSC center for biometric verification. Official fee: Rs 0."
        )

    def translate_department(self, dept_name: str) -> str:
        return dept_name


# =====================================================================
# 3. HINDI PIPELINE (हिन्दी)
# =====================================================================
class HindiPipeline(BaseLanguagePipeline):
    def __init__(self):
        super().__init__(lang_code="hi", lang_name="Hindi (हिन्दी)", tts_voice="hi-IN-SwaraNeural")

    def get_greeting(self) -> str:
        return (
            "नमस्ते! JanVaani में आपका स्वागत है। यह आपका वॉइस-फर्स्ट नागरिक सेवा पोर्टल है — "
            "शून्य फॉर्म, बिल्कुल मुफ्त (सरकारी शुल्क: रु 0)। आपके इलाके में अभी क्या समस्या है? "
            "कृपया विस्तार से बताएं।"
        )

    def get_problem_prompt(self) -> str:
        return (
            "आपके इलाके में अभी क्या समस्या है? "
            "(जैसे: पीने का पानी नहीं आ रहा, नाली जाम, स्ट्रीट लाइट खराब, सड़क टूटी हुई है) कृपया साफ बताएं।"
        )

    def get_when_prompt(self, dept: str | None, cat: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        return f"समस्या दर्ज की गई: {d_name} ({cat or 'नागरिक सेवा'})। यह समस्या कितने दिनों या कब से है? कृपया थोड़ा विस्तार से बताएं।"

    def get_address_and_phone_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "वार्ड"
        return f"{w_text} ({d_name}) नोट हो गया। कृपया अपना पता, पास का लैंडमार्क और संपर्क फोन नंबर बताएं।"

    def get_ward_and_phone_prompt(self) -> str:
        return "समस्या नोट हो गई है। कृपया अपना वार्ड नंबर, लैंडमार्क और 10 अंकों का फोन नंबर बताएं।"

    def get_landmark_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "वार्ड"
        return f"{w_text} और {d_name} नोट हो गया। बस पास का लैंडमार्क और फोन नंबर बताएं।"

    def get_evidence_prompt(self, dept: str | None, ward: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "वार्ड"
        return f"{w_text} ({d_name}) पता नोट हो गया। सबूत के लिए फोटो या वीडियो जोड़ें (या 'छोड़ें' बोलें)।"

    def get_ask_tracking_id(self) -> str:
        return "कृपया अपनी शिकायत ट्रैकिंग आईडी (जैसे: JV-2026-4021) बताएं।"

    def get_ticket_not_found(self, tracking_id: str) -> str:
        return f"क्षमा करें, शिकायत संख्या {tracking_id} नहीं मिली। कृपया ट्रैकिंग आईडी जांचें।"

    def get_ticket_confirmation(
        self,
        tracking_id: str,
        dept: str,
        sla_hours: int = 72,
        cluster_cnt: int = 1,
        ward: str = "Ward",
        district: str = "Coimbatore",
    ) -> str:
        cluster_note = f" ({ward} में {cluster_cnt} शिकायतें जुड़ी हुई हैं)" if cluster_cnt >= 2 else ""
        d_name = self.translate_department(dept)
        return (
            f"आपकी शिकायत {tracking_id} सरकारी विभाग ({d_name}) और {district} जिला अधिकारी को भेज दी गई है{cluster_note}। "
            f"सरकारी शुल्क रु 0 है और निवारण समय सीमा: {sla_hours} घंटे है। अधिकारी के समाधान के बाद पुष्टि करें।"
        )

    def get_status_reply(
        self,
        tracking_id: str,
        status: str,
        dept: str,
        ward: str,
        assigned_officer: str | None,
    ) -> str:
        d_name = self.translate_department(dept)
        off_text = assigned_officer or "वार्ड डेस्क"
        return f"शिकायत {tracking_id} ({d_name}, {ward}) वर्तमान में '{status}' स्थिति में है। नियुक्त अधिकारी: {off_text}।"

    def get_bribe_alert_reply(self) -> str:
        return (
            "गोपनीय सुरक्षा मोड सक्रिय: आपकी पहचान सुरक्षित है। प्रत्येक नागरिक सेवा का सरकारी शुल्क रु 0 है। "
            "किसी भी दलाल को पैसे न दें; आपकी रिपोर्ट सतर्कता विभाग को भेज दी गई है।"
        )

    def get_scheme_reply(self, scheme_names: list[str]) -> str:
        names = ", ".join(scheme_names[:3])
        return f"आपके लिए सरकारी योजनाएं: {names}। आधिकारिक आवेदन शुल्क रु 0 है।"

    def get_ekyc_reply(self) -> str:
        return (
            "ई-केवाईसी सहायता: आपके आधार और NPCI बैंक खाते के मिलान में समस्या हो सकती है। "
            "नजदीकी सीएससी केंद्र पर बायोमेट्रिक जांच कराएं और NPCI सुधार फॉर्म जमा करें। आधिकारिक शुल्क रु 0 है।"
        )

    def translate_department(self, dept_name: str) -> str:
        translations = {
            "Water Board": "जल बोर्ड",
            "Electricity Board": "विद्युत विभाग",
            "Municipal Sanitation": "नगर निगम स्वच्छता विभाग",
            "Public Works (Roads)": "लोक निर्माण (सड़क विभाग)",
            "Food & Civil Supplies": "खाद्य एवं नागरिक आपूर्ति",
            "Municipal General": "नगर निगम सामान्य प्रशासन",
        }
        return translations.get(dept_name, dept_name)


# =====================================================================
# 4. TELUGU PIPELINE (తెలుగు)
# =====================================================================
class TeluguPipeline(BaseLanguagePipeline):
    def __init__(self):
        super().__init__(lang_code="te", lang_name="Telugu (తెలుగు)", tts_voice="te-IN-ShrutiNeural")

    def get_greeting(self) -> str:
        return (
            "నమస్కారం! JanVaani కి స్వాగతం. ఇది మీ వాయిస్-ఫస్ట్ పౌర సేవా పోర్టల్ — "
            "ఫారమ్‌లు లేవు, ఉచిత ప్రజా సేవ (రుసుము: రూ 0). మీ ప్రాంతంలో ప్రస్తుతం మీరు ఎదుర్కొంటున్న "
            "సమస్య ఏమిటి? దయచేసి స్పష్టంగా చెప్పండి."
        )

    def get_problem_prompt(self) -> str:
        return (
            "మీ ప్రాంతంలో మీరు ఎదుర్కొంటున్న సమస్య ఏమిటి? "
            "(ఉదాహరణ: త్రాగునీరు రాకపోవడం, డ్రైనేజీ సమస్య, వీధి దీపం పనిచేయకపోవడం, రోడ్డు పాడవడం) దయచేసి చెప్పండి."
        )

    def get_when_prompt(self, dept: str | None, cat: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        return f"సమస్య గుర్తించబడింది: {d_name} ({cat or 'పౌర సేవ'}). ఈ సమస్య ఎన్ని రోజులుగా ఉంది? దయచేసి వివరంగా చెప్పండి."

    def get_address_and_phone_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "వార్డు"
        return f"{w_text} ({d_name}) నమోదైంది. మీ వీధి చిరునామా, దగ్గరలోని ల్యాండ్‌మార్క్ మరియు 10 అంకెల ఫోన్ నంబర్ చెప్పండి."

    def get_ward_and_phone_prompt(self) -> str:
        return "సమస్య నమోదైంది. దయచేసి మీ వార్డు నంబర్, ల్యాండ్‌మార్క్ మరియు ఫోన్ నంబర్ చెప్పండి."

    def get_landmark_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "వార్డు"
        return f"{w_text} ({d_name}) నమోదైంది. దగ్గరలోని ల్యాండ్‌మార్క్ మరియు ఫోన్ నంబర్ చెప్పండి."

    def get_evidence_prompt(self, dept: str | None, ward: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "వార్డు"
        return f"{w_text} ({d_name}) చిరునామా నమోదైంది. ఆధారంగా ఫోటో లేదా వీడియో జత చేయండి (లేదా 'Skip' చెప్పండి)."

    def get_ask_tracking_id(self) -> str:
        return "దయచేసి మీ ఫిర్యాదు ట్రాకింగ్ ఐడీని (ఉదాహరణ: JV-2026-4021) చెప్పండి."

    def get_ticket_not_found(self, tracking_id: str) -> str:
        return f"క్షమించండి, {tracking_id} ఫిర్యాదు సంఖ్య కనిపించలేదు. దయచేసి ట్రాకింగ్ ఐడీని సరిచూసుకోండి."

    def get_ticket_confirmation(
        self,
        tracking_id: str,
        dept: str,
        sla_hours: int = 72,
        cluster_cnt: int = 1,
        ward: str = "Ward",
        district: str = "Coimbatore",
    ) -> str:
        cluster_note = f" ({ward} లో {cluster_cnt} ఫిర్యాదులు క్లస్టర్ చేయబడ్డాయి)" if cluster_cnt >= 2 else ""
        d_name = self.translate_department(dept)
        return (
            f"మీ ఫిర్యాదు {tracking_id} ప్రభుత్వ విభాగానికి ({d_name}) మరియు {district} జిల్లా అధికారికి పంపబడింది{cluster_note}. "
            f"ప్రభుత్వ రుసుము రూ 0, పరిష్కార సమయం: {sla_hours} గంటలు. అధికారి పరిష్కరించిన తర్వాత ధృవీకరించండి."
        )

    def get_status_reply(
        self,
        tracking_id: str,
        status: str,
        dept: str,
        ward: str,
        assigned_officer: str | None,
    ) -> str:
        d_name = self.translate_department(dept)
        off_text = assigned_officer or "వార్డు డెస్క్"
        return f"ఫిర్యాదు {tracking_id} ({d_name}, {ward}) ప్రస్తుతం '{status}' స్థితిలో ఉంది. కేటాయించిన అధికారి: {off_text}."

    def get_bribe_alert_reply(self) -> str:
        return (
            "గోప్యతా మోడ్ ఆన్‌లో ఉంది: మీ వివరాలు సురక్షితం. ప్రభుత్వ సేవల రుసుము రూ 0. "
            "ఎవరికీ లంచం ఇవ్వకండి; మీ నివేదిక విజిలెన్స్‌కు పంపబడింది."
        )

    def get_scheme_reply(self, scheme_names: list[str]) -> str:
        names = ", ".join(scheme_names[:3])
        return f"మీకు అర్హత ఉన్న ప్రభుత్వ పథకాలు: {names}. దరఖాస్తు రుసుము రూ 0."

    def get_ekyc_reply(self) -> str:
        return (
            "ఇ-కేవైసీ సహాయం: మీ ఆధార్ మరియు బ్యాంక్ సీడింగ్‌లో సమస్య ఉండవచ్చు. "
            "సమీప మీసేవా కేంద్రంలో బయోమెట్రిక్ సరిచూసుకోండి. రుసుము రూ 0."
        )

    def translate_department(self, dept_name: str) -> str:
        translations = {
            "Water Board": "నీటి సరఫరా మరియు మురుగునీటి బోర్డు",
            "Electricity Board": "విద్యుత్ శాఖ",
            "Municipal Sanitation": "మున్సిపల్ పారిశుధ్యం",
            "Public Works (Roads)": "రోడ్లు మరియు భవనాల శాఖ",
            "Food & Civil Supplies": "పౌర సరఫరాల శాఖ",
            "Municipal General": "మున్సిపల్ సాధారణ పరిపాలన",
        }
        return translations.get(dept_name, dept_name)


# =====================================================================
# 5. KANNADA PIPELINE (ಕನ್ನಡ)
# =====================================================================
class KannadaPipeline(BaseLanguagePipeline):
    def __init__(self):
        super().__init__(lang_code="kn", lang_name="Kannada (ಕನ್ನಡ)", tts_voice="kn-IN-SapnaNeural")

    def get_greeting(self) -> str:
        return (
            "ನಮಸ್ಕಾರ! JanVaani ಗೆ ಸ್ವಾಗತ. ಇದು ನಿಮ್ಮ ಧ್ವನಿ ಆಧಾರಿತ ನಾಗರಿಕ ಸೇವಾ ಪೋರ್ಟಲ್ — "
            "ಯಾವುದೇ ಅರ್ಜಿಗಳಿಲ್ಲ, ಸಂಪೂರ್ಣ ಉಚಿತ (ಶುಲ್ಕ: ರೂ 0). ನಿಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ ನೀವು ಎದುರಿಸುತ್ತಿರುವ "
            "ಪ್ರಸ್ತುತ ಸಮಸ್ಯೆ ಏನು? ದಯವಿಟ್ಟು ಸ್ಪಷ್ಟವಾಗಿ ಹೇಳಿ."
        )

    def get_problem_prompt(self) -> str:
        return (
            "ನಿಮ್ಮ ಪ್ರದೇಶದಲ್ಲಿ ನೀವು ಎದುರಿಸುತ್ತಿರುವ ಸಮಸ್ಯೆ ಏನು? "
            "(ಉದಾಹರಣೆಗೆ: ಕುಡಿಯುವ ನೀರು ಬರುತ್ತಿಲ್ಲ, ಚರಂಡಿ ಸಮಸ್ಯೆ, ಬೀದಿ ದೀಪ ಹಾಳಾಗಿದೆ, ರಸ್ತೆ ಹಾನಿ) ದಯವಿಟ್ಟು ಹೇಳಿ."
        )

    def get_when_prompt(self, dept: str | None, cat: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        return f"ಸಮಸ್ಯೆ ದಾಖಲಾಗಿದೆ: {d_name} ({cat or 'ನಾಗರಿಕ ಸೇವೆ'}). ಈ ಸಮಸ್ಯೆ ಎಷ್ಟು ದಿನಗಳಿಂದ ಇದೆ? ದಯವಿಟ್ಟು ಸಂಕ್ಷಿಪ್ತವಾಗಿ ವಿವರ ನೀಡಿ."

    def get_address_and_phone_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "ವಾರ್ಡ್"
        return f"{w_text} ({d_name}) ದಾಖಲಾಗಿದೆ. ನಿಮ್ಮ ವಿಳಾಸ, ಹತ್ತಿರದ ಗುರುತಿನ ಸ್ಥಳ (ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್) ಮತ್ತು 10 ಅಂಕಿಯ ಫೋನ್ ಸಂಖ್ಯೆ ಹೇಳಿ."

    def get_ward_and_phone_prompt(self) -> str:
        return "ದೂರು ದಾಖಲಾಗಿದೆ. ನಿಮ್ಮ ವಾರ್ಡ್ ಸಂಖ್ಯೆ, ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್ ಮತ್ತು ಫೋನ್ ಸಂಖ್ಯೆ ಹೇಳಿ."

    def get_landmark_prompt(self, ward: str | None, dept: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "ವಾರ್ಡ್"
        return f"{w_text} ({d_name}) ದಾಖಲಾಗಿದೆ. ಹತ್ತಿರದ ಲ್ಯಾಂಡ್‌ಮಾರ್ಕ್ ಮತ್ತು ಫೋನ್ ಸಂಖ್ಯೆ ಹೇಳಿ."

    def get_evidence_prompt(self, dept: str | None, ward: str | None) -> str:
        d_name = self.translate_department(dept or "Municipal General")
        w_text = ward or "ವಾರ್ಡ್"
        return f"{w_text} ({d_name}) ವಿಳಾಸ ದಾಖಲಾಗಿದೆ. ಸಾಕ್ಷಿಯಾಗಿ ಫೋಟೋ ಅಥವಾ ವೀಡಿಯೋ ಲಗತ್ತಿಸಿ (ಅಥವಾ 'Skip' ಹೇಳಿ)."

    def get_ask_tracking_id(self) -> str:
        return "ದಯವಿಟ್ಟು ನಿಮ್ಮ ದೂರು ಟ್ರ್ಯಾಕಿಂಗ್ ಐಡಿ (ಉದಾಹರಣೆಗೆ: JV-2026-4021) ತಿಳಿಸಿ."

    def get_ticket_not_found(self, tracking_id: str) -> str:
        return f"ಕ್ಷಮಿಸಿ, {tracking_id} ದೂರು ಸಂಖ್ಯೆ ಕಂಡುಬಂದಿಲ್ಲ. ದಯವಿಟ್ಟು ಟ್ರ್ಯಾಕಿಂಗ್ ಐಡಿ ಪರಿಶೀಲಿಸಿ."

    def get_ticket_confirmation(
        self,
        tracking_id: str,
        dept: str,
        sla_hours: int = 72,
        cluster_cnt: int = 1,
        ward: str = "Ward",
        district: str = "Coimbatore",
    ) -> str:
        cluster_note = f" ({ward} ನಲ್ಲಿ {cluster_cnt} ದೂರುಗಳು ದಾಖಲಾಗಿವೆ)" if cluster_cnt >= 2 else ""
        d_name = self.translate_department(dept)
        return (
            f"ನಿಮ್ಮ ದೂರು {tracking_id} ಸರ್ಕಾರಿ ಇಲಾಖೆಗೆ ({d_name}) ಮತ್ತು {district} ಜಿಲ್ಲಾ ಅಧಿಕಾರಿಗೆ ಕಳುಹಿಸಲಾಗಿದೆ{cluster_note}. "
            f"ಸರ್ಕಾರಿ ಶುಲ್ಕ ರೂ 0, ಪರಿಹಾರ ಕಾಲಾವಧಿ: {sla_hours} ಗಂಟೆಗಳು. ಅಧಿಕಾರಿ ಪರಿಶೀಲಿಸಿದ ನಂತರ ದೃಢೀಕರಿಸಿ."
        )

    def get_status_reply(
        self,
        tracking_id: str,
        status: str,
        dept: str,
        ward: str,
        assigned_officer: str | None,
    ) -> str:
        d_name = self.translate_department(dept)
        off_text = assigned_officer or "ವಾರ್ಡ್ ಡೆಸ್ಕ್"
        return f"ದೂರು {tracking_id} ({d_name}, {ward}) ಪ್ರಸ್ತುತ '{status}' ಸ್ಥಿತಿಯಲ್ಲಿದೆ. ನಿಯೋಜಿತ ಅಧಿಕಾರಿ: {off_text}."

    def get_bribe_alert_reply(self) -> str:
        return (
            "ಗೌಪ್ಯತೆ ರಕ್ಷಣೆ ಸಕ್ರಿಯವಾಗಿದೆ: ನಿಮ್ಮ ಮಾಹಿತಿ ರಹಸ್ಯವಾಗಿರುತ್ತದೆ. ನಾಗರಿಕ ಸೇವೆಗೆ ಶುಲ್ಕ ರೂ 0. "
            "ಯಾರಿಗೂ ಲಂಚ ನೀಡಬೇಡಿ; ನಿಮ್ಮ ವರದಿ ವಿಜಿಲೆನ್ಸ್‌ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ."
        )

    def get_scheme_reply(self, scheme_names: list[str]) -> str:
        names = ", ".join(scheme_names[:3])
        return f"ನಿಮಗಾಗಿ ಲಭ್ಯವಿರುವ ಸರ್ಕಾರಿ ಯೋಜನೆಗಳು: {names}. ಅಧಿಕೃತ ಅರ್ಜಿ ಶುಲ್ಕ ರೂ 0."

    def get_ekyc_reply(self) -> str:
        return (
            "ಇ-ಕೆವೈಸಿ ಮಾರ್ಗದರ್ಶಿ: ನಿಮ್ಮ ಆಧಾರ್ ಮತ್ತು ಬ್ಯಾಂಕ್ ಖಾತೆ ಜೋಡಣೆಯಲ್ಲಿ ತೊಂದರೆ ಇರಬಹುದು. "
            "ಸಮೀಪದ ಗ್ರಾಮ ಒನ್ ಅಥವಾ ಸಿಎಸ್‌ಸಿ ಕೇಂದ್ರದಲ್ಲಿ ಪರಿಶೀಲಿಸಿ. ಶುಲ್ಕ ರೂ 0."
        )

    def translate_department(self, dept_name: str) -> str:
        translations = {
            "Water Board": "ಜಲ ಮಂಡಳಿ ಮತ್ತು ಒಳಚರಂಡಿ",
            "Electricity Board": "ವಿದ್ಯುತ್ ಸರಬರಾಜು ಇಲಾಖೆ",
            "Municipal Sanitation": "ನಗರ ಸಭೆ ನೈರ್ಮಲ್ಯ ಇಲಾಖೆ",
            "Public Works (Roads)": "ಲೋಕೋಪಯೋಗಿ (ರಸ್ತೆ ಇಲಾಖೆ)",
            "Food & Civil Supplies": "ಆಹಾರ ಮತ್ತು ನಾಗರಿಕ ಸರಬರಾಜು",
            "Municipal General": "ನಗರ ಸಭೆ ಸಾಮಾನ್ಯ ಆಡಳಿತ",
        }
        return translations.get(dept_name, dept_name)


# Registry of Language Pipelines
LANGUAGE_PIPELINES: dict[str, BaseLanguagePipeline] = {
    "ta": TamilPipeline(),
    "en": EnglishPipeline(),
    "hi": HindiPipeline(),
    "te": TeluguPipeline(),
    "kn": KannadaPipeline(),
}


def get_language_pipeline(lang_code: str) -> BaseLanguagePipeline:
    """Return the dedicated, isolated pipeline for the specified language."""
    clean_code = (lang_code or "ta")[:2].lower()
    return LANGUAGE_PIPELINES.get(clean_code, LANGUAGE_PIPELINES["ta"])
