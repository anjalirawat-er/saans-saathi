"""Deterministic rule-based fallback advisory engine for Saans Saathi."""
import datetime
from typing import List, Optional
from app.models.schemas import (
    AdvisoryRequest,
    AdvisoryResponse,
    AQIReading,
    AQICategory,
    CommuteMode,
    DailyRoutinePlan,
    FamilyMembers,
    IndoorAirQualityHack,
    Language,
    SustainableSwap,
    TimeWindowRecommendation,
)


def _find_best_time_window(aqi_data: AQIReading, lang: Language) -> str:
    """Determine best daytime window based on hourly forecast or default diurnal curve."""
    if aqi_data.us_aqi >= 300:
        return (
            "Avoid going outside today if possible"
            if lang == Language.EN
            else "आज जहां तक संभव हो बाहर जाने से बचें"
        )

    # Check daytime hourly points (between 11:00 and 16:00)
    best_hour_str = None
    min_pm = 999.0
    for pt in aqi_data.hourly_forecast:
        # Check hour
        try:
            hour = int(pt.time[-5:-3])
            if 11 <= hour <= 16:
                if pt.pm2_5 < min_pm:
                    min_pm = pt.pm2_5
                    best_hour_str = f"{hour:02d}:00 - {hour+2:02d}:00"
        except Exception:
            pass

    if best_hour_str:
        return (
            f"{best_hour_str} (Daytime thermal dispersion)"
            if lang == Language.EN
            else f"{best_hour_str} (दोपहर का समय, जब प्रदूषण अपेक्षाकृत कम रहता है)"
        )

    return (
        "1:00 PM - 3:30 PM (Peak solar heating disperses ground smog)"
        if lang == Language.EN
        else "दोपहर 1:00 - 3:30 बजे (धूप निकलने पर सतह पर प्रदूषण कम होता है)"
    )


def build_daily_routine(
    request: AdvisoryRequest, aqi_data: AQIReading
) -> DailyRoutinePlan:
    """Generate personalised daily routine based on AQI and vulnerability profile."""
    lang = request.language
    aqi = aqi_data.us_aqi
    is_vulnerable = request.family.has_any_vulnerable
    best_time = _find_best_time_window(aqi_data, lang)

    # Summary
    if lang == Language.EN:
        if aqi <= 50:
            summary = "Great air quality today! It is safe for all outdoor exercises and activities."
        elif aqi <= 100:
            summary = (
                "Moderate air quality. Safe for general public, but sensitive family members should pace outdoor exertion."
                if is_vulnerable
                else "Moderate air quality. Safe for normal outdoor activities."
            )
        elif aqi <= 150:
            summary = (
                "Unhealthy for sensitive groups. Children, elderly, and those with asthma should limit heavy outdoor exertion."
                if is_vulnerable
                else "Moderate pollution levels. Healthy individuals can commute normally; avoid rigorous outdoor workouts."
            )
        elif aqi <= 200:
            summary = "Unhealthy air quality. Thermal inversions are trapping emissions. Wear an N95 mask outdoors and shift workouts indoors."
        elif aqi <= 300:
            summary = "Very Unhealthy air alert. High concentration of toxic fine particulates. Keep children and elderly strictly indoors."
        else:
            summary = "Hazardous air emergency! Atmospheric stagnation has created severe smog. Avoid all non-emergency outdoor exposure."
    else:
        if aqi <= 50:
            summary = "आज हवा बहुत स्वच्छ और संतोषजनक है! सभी बाहरी गतिविधियां और व्यायाम सुरक्षित हैं।"
        elif aqi <= 100:
            summary = (
                "वायु गुणवत्ता मध्यम है। सामान्य गतिविधियां ठीक हैं, पर संवेदनशील परिजन अधिक थकान वाले काम से बचें।"
                if is_vulnerable
                else "वायु गुणवत्ता सामान्य रूप से स्वीकार्य है।"
            )
        elif aqi <= 150:
            summary = (
                "संवेदनशील समूहों के लिए हवा अस्वस्थ है। बच्चों, बुजुर्गों और दमा/हृदय रोगियों को बाहर भारी श्रम से बचना चाहिए।"
                if is_vulnerable
                else "प्रदूषण का स्तर बढ़ा हुआ है। भारी आउटडोर व्यायाम से बचें।"
            )
        elif aqi <= 200:
            summary = "वायु गुणवत्ता अस्वस्थ है। बाहर निकलते समय N95 मास्क अवश्य लगाएं और बच्चों को बाहर खेलने न भेजें।"
        elif aqi <= 300:
            summary = "गंभीर प्रदूषण चेतावनी! जहरीले सूक्ष्म कण हवा में जमे हैं। बुजुर्ग और बच्चे पूरी तरह घर के अंदर रहें।"
        else:
            summary = "आपातकालीन खतरनाक स्थिति! स्मॉग का स्तर बहुत अधिक है। किसी भी बाहरी गतिविधि से बचें।"

    # Morning Window
    if lang == Language.EN:
        morning_action = (
            "Avoid morning jogs and outdoor physical play; exercise indoors."
            if aqi > 100
            else "Safe for morning walks and routines."
        )
        morning_reason = (
            "Ground thermal inversion traps vehicular exhaust and dust close to breathing height in early morning hours."
            if aqi > 100
            else "Early morning air is clean and comfortable."
        )

        afternoon_action = (
            "Ideal window for outdoor errands, market visits, or essential commute."
            if aqi <= 250
            else "Keep outdoor trips brief and strictly wear an N95 mask."
        )
        afternoon_reason = (
            "Solar radiation warms the ground, expanding atmospheric mixing height and significantly lowering surface PM2.5."
        )

        evening_action = (
            "Close all external doors/windows; wear N95 mask during evening commute."
            if aqi > 100
            else "Normal evening routine."
        )
        evening_reason = (
            "Evening rush-hour traffic combined with falling temperatures traps fresh tailpipe emissions near the ground."
            if aqi > 100
            else "Pleasant evening conditions."
        )

        windows = [
            TimeWindowRecommendation(
                time_slot="Morning (6:00 AM - 10:00 AM)",
                action=morning_action,
                aqi_forecast=int(aqi * 1.15) if aqi > 50 else aqi,
                reason=morning_reason,
            ),
            TimeWindowRecommendation(
                time_slot="Afternoon (12:00 PM - 4:00 PM)",
                action=afternoon_action,
                aqi_forecast=int(aqi * 0.85),
                reason=afternoon_reason,
            ),
            TimeWindowRecommendation(
                time_slot="Evening (6:00 PM - 9:30 PM)",
                action=evening_action,
                aqi_forecast=int(aqi * 1.1),
                reason=evening_reason,
            ),
        ]
    else:
        morning_action = (
            "सुबह की सैर और आउटडोर खेल टालें; घर पर योग या व्यायाम करें।"
            if aqi > 100
            else "सुबह की सैर और सामान्य दिनचर्या के लिए सुरक्षित।"
        )
        morning_reason = (
            "सुबह की ठंडी हवा में जमीनी स्तर पर धुआं और प्रदूषण फंस जाता है, जो फेफड़ों पर दबाव डालता है।"
            if aqi > 100
            else "सुबह की हवा स्वच्छ और सुखद है।"
        )

        afternoon_action = (
            "जरूरी बाहरी कामों या खरीदारी के लिए यह सबसे उपयुक्त समय है।"
            if aqi <= 250
            else "बाहरी काम न्यूनतम रखें और N95 मास्क पहनें।"
        )
        afternoon_reason = (
            "दोपहर में धूप निकलने से हवा का फैलाव होता है और सतह पर PM2.5 की सघनता घट जाती है।"
        )

        evening_action = (
            "शाम को खिड़की-दरवाजे बंद रखें; शाम के सफर में मास्क लगाएं।"
            if aqi > 100
            else "सामान्य शाम की दिनचर्या।"
        )
        evening_reason = (
            "शाम के समय ट्रैफिक का धुआं और गिरता तापमान प्रदूषण को दोबारा बढ़ा देता है।"
            if aqi > 100
            else "शाम का वातावरण अनुकूल है।"
        )

        windows = [
            TimeWindowRecommendation(
                time_slot="सुबह (6:00 AM - 10:00 AM)",
                action=morning_action,
                aqi_forecast=int(aqi * 1.15) if aqi > 50 else aqi,
                reason=morning_reason,
            ),
            TimeWindowRecommendation(
                time_slot="दोपहर (12:00 PM - 4:00 PM)",
                action=afternoon_action,
                aqi_forecast=int(aqi * 0.85),
                reason=afternoon_reason,
            ),
            TimeWindowRecommendation(
                time_slot="शाम (6:00 PM - 9:30 PM)",
                action=evening_action,
                aqi_forecast=int(aqi * 1.1),
                reason=evening_reason,
            ),
        ]

    return DailyRoutinePlan(
        summary=summary,
        best_time_to_go_out=best_time,
        windows=windows,
    )


def build_indoor_hacks(
    request: AdvisoryRequest, aqi_data: AQIReading
) -> List[IndoorAirQualityHack]:
    """Generate indoor air quality hacks tailored to air purifier ownership."""
    lang = request.language
    has_purifier = request.has_air_purifier
    hacks: List[IndoorAirQualityHack] = []

    if has_purifier:
        if lang == Language.EN:
            hacks.append(
                IndoorAirQualityHack(
                    title="Strategic Purifier Placement & Continuous Low-Speed Flow",
                    description=(
                        "Position your air purifier in the center of the occupied room (e.g. bedroom or living room), "
                        "at least 2 feet away from walls and curtains. Keep it running on a silent continuous mode rather than turning it off."
                    ),
                    impact_explanation=(
                        "Maintains a consistent Clean Air Delivery Rate (CADR), reducing indoor PM2.5 by 70–85% compared to outdoor air."
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="Bi-Weekly Pre-Filter Vacuuming",
                    description=(
                        "Open the front panel and gently vacuum or wash the nylon pre-filter every 10–14 days. Ensure it is completely dry before reinstalling."
                    ),
                    impact_explanation=(
                        "Prevents coarse dust from clogging the microscopic HEPA matrix, extending HEPA life by ~40% and preserving 99.97% fine particle retention."
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="Controlled 15-Minute Afternoon Air Exchange",
                    description=(
                        "Between 1:00 PM and 3:00 PM (when outdoor AQI dips), crack opposing windows for 15 minutes to vent carbon dioxide, then seal and set purifier to Turbo for 20 minutes."
                    ),
                    impact_explanation=(
                        "Reduces indoor CO2 and TVOC buildup (which causes headaches and drowsiness) while allowing the HEPA filter to rapidly scrub newly entered PM2.5."
                    ),
                )
            )
        else:
            hacks.append(
                IndoorAirQualityHack(
                    title="प्यूरीफायर की सही स्थिति और निरंतर संचालन",
                    description=(
                        "एयर प्यूरीफायर को दीवार या पर्दों से कम से कम 2 फीट दूर कमरे के केंद्र में रखें। इसे बार-बार बंद करने के बजाय कम गति पर लगातार चलने दें।"
                    ),
                    impact_explanation=(
                        "हवा का उचित चक्रीय प्रवाह बना रहता है, जिससे बाहरी हवा की तुलना में कमरे का PM2.5 स्तर 70-85% तक घट जाता है।"
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="प्री-फिल्टर की पाक्षिक सफाई",
                    description=(
                        "हर 10-14 दिनों में प्यूरीफायर का बाहरी नायलॉन प्री-फिल्टर वैक्यूम या धोकर साफ करें। पूरी तरह सूखने पर ही वापस लगाएं।"
                    ),
                    impact_explanation=(
                        "मोटे धूल के कण मुख्य HEPA फिल्टर को जाम नहीं करते, जिससे HEPA की आयु 40% बढ़ती है और बारीक कणों को छानने की क्षमता बरकरार रहती है।"
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="दोपहर में 15 मिनट का नियंत्रित वेंटिलेशन",
                    description=(
                        "दोपहर 1 से 3 बजे के बीच 15 मिनट के लिए आमने-सामने की खिड़कियां थोड़ी खोलें, फिर बंद करके प्यूरीफायर को 20 मिनट टर्बो मोड पर चलाएं।"
                    ),
                    impact_explanation=(
                        "कमरे में जमी कार्बन डाइऑक्साइड और हानिकारक गैसें बाहर निकल जाती हैं और प्यूरीफायर ताजे प्रदूषण को तुरंत सोख लेता है।"
                    ),
                )
            )
    else:
        # User does not have an air purifier
        if lang == Language.EN:
            hacks.append(
                IndoorAirQualityHack(
                    title="Damp Microfiber Mopping (Zero Dry Sweeping)",
                    description=(
                        "Always use a damp microfiber mop to clean floors and wipe surfaces. Never use a dry grass or plastic broom inside living spaces."
                    ),
                    impact_explanation=(
                        "Dry sweeping aerosolizes settled toxic PM10 and PM2.5 back into the breathing zone for 2–3 hours. Wet mopping removes 65–75% of indoor surface dust without resuspension."
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="Strict Elimination of Indoor Combustion & Fragrances",
                    description=(
                        "Do not burn incense (agarbatti), dhoop, scented candles, or mosquito coils indoors. Always operate kitchen exhaust fans while cooking."
                    ),
                    impact_explanation=(
                        "A single burning agarbatti or mosquito coil can spike indoor PM2.5 above 400 µg/m³ and releases benzene and formaldehyde. Eliminating it prevents extreme indoor exposure."
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="Wet Towel Window Draught Barriers",
                    description=(
                        "Place damp rolled towels or foam draft stoppers along loose window sills and under exterior entry doors during evening and morning smog peaks."
                    ),
                    impact_explanation=(
                        "Cuts micro-gap passive air infiltration by 30–45%, acting as a mechanical particulate trap before outdoor air reaches your bedroom."
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="DIY Fan Air Cleaner (Box Fan + MERV 13 Filter)",
                    description=(
                        "Tape a standard MERV-13 / HEPA furnace filter to the back of an ordinary table or pedestal box fan, sealing the edges tightly."
                    ),
                    impact_explanation=(
                        "Scientific studies (Corsi-Rosenthal Box principle) prove this reduces room PM2.5 by ~50% at less than 15% the cost of commercial air purifiers."
                    ),
                )
            )
        else:
            hacks.append(
                IndoorAirQualityHack(
                    title="गीला पोछा लगाएं (सूखी झाड़ू से पूरी तरह बचें)",
                    description=(
                        "फर्श और खुली सतहों को हमेशा नम माइक्रोफाइबर कपड़े या पोछे से साफ करें। कमरे के अंदर सूखी सींक वाली झाड़ू बिल्कुल न लगाएं।"
                    ),
                    impact_explanation=(
                        "सूखी झाड़ू से फर्श पर बैठे सूक्ष्म कण दोबारा हवा में 2-3 घंटे के लिए तैरने लगते हैं। गीला पोछा 65-75% धूल कणों को बिना हवा में उड़ाए साफ कर देता है।"
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="अगरबत्ती, धूप और मच्छर कॉइल पर रोक",
                    description=(
                        "कमरे के अंदर अगरबत्ती, धूपबत्ती, सुगंधित मोमबत्तियां या मच्छर कॉइल न जलाएं। खाना बनाते समय रसोई का एग्जॉस्ट फैन हमेशा चलाएं।"
                    ),
                    impact_explanation=(
                        "एक अगरबत्ती या कॉइल जलाने से घर के अंदर PM2.5 का स्तर 400 µg/m³ के खतरनाक आंकड़े को पार कर जाता है। इसे रोकने से फेफड़ों पर जहरीला भार नहीं पड़ता।"
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="खिड़कियों और दरवाजों पर नम तौलिये की सीलिंग",
                    description=(
                        "खिड़कियों की दरारों और मुख्य दरवाजे के नीचे गीले तौलिये या फोम स्ट्रिप्स लगाएं, विशेष रूप से सुबह और शाम के समय।"
                    ),
                    impact_explanation=(
                        "बाहरी जहरीले स्मॉग का कमरे के अंदर रिसना 30-45% तक कम हो जाता है, जिससे सोते समय स्वच्छ हवा मिलती है।"
                    ),
                )
            )
            hacks.append(
                IndoorAirQualityHack(
                    title="घरेलू पंखा और फिल्टर जुगाड़ (DIY एयर क्लीनर)",
                    description=(
                        "एक टेबल फैन या छोटे बॉक्स फैन के पीछे MERV-13 या HEPA फिल्टर शीट को टेप से अच्छी तरह चिपकाकर चलाएं।"
                    ),
                    impact_explanation=(
                        "यह सरल तरीका बिना महंगे प्यूरीफायर के भी कमरे के PM2.5 स्तर को लगभग 50% तक कम करने में वैज्ञानिक रूप से सक्षम है।"
                    ),
                )
            )

    return hacks


def build_sustainable_swaps(
    request: AdvisoryRequest, aqi_data: AQIReading
) -> List[SustainableSwap]:
    """Generate sustainable swaps based on commute mode and daily urban routines."""
    lang = request.language
    commute = request.commute_mode
    swaps: List[SustainableSwap] = []

    if commute in [CommuteMode.WALKING, CommuteMode.CYCLING]:
        if lang == Language.EN:
            swaps.append(
                SustainableSwap(
                    title="Shift to Green Corridors & Certified N95 Mask",
                    current_practice="Walking or cycling directly along high-traffic arterial roads without particulate respiratory protection.",
                    recommended_swap="Reroute through residential green corridors or parks, and wear a well-fitted NIOSH-approved N95 mask.",
                    impact_metric="95% reduction in inhaled PM2.5 and 50% lower exposure to diesel black carbon.",
                    impact_explanation="Urban arterial roads have 3-5x higher toxic soot concentrations from heavy truck/bus tailpipes. Distance from traffic combined with electrostatically charged N95 fibers filters sub-micron particles.",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="Combine Active Commute with Metro Transit",
                    current_practice="Sustained physical cardio exertion outdoors during high AQI mornings.",
                    recommended_swap="Cycle/walk only to the nearest Metro/rail station; utilize underground air-conditioned transit for longer legs.",
                    impact_metric="Reduces respiratory volume intake of polluted air by ~65%.",
                    impact_explanation="During heavy breathing while cycling, minute ventilation increases up to 400%, deeply depositing toxins in the alveoli. Metro cars feature sealed ventilation and lower PM2.5.",
                )
            )
        else:
            swaps.append(
                SustainableSwap(
                    title="हरित रास्तों का चयन और प्रमाणित N95 मास्क",
                    current_practice="मुख्य भारी ट्रैफिक वाली सड़कों पर बिना मास्क पैदल या साइकिल से चलना।",
                    recommended_swap="पार्क या आवासीय हरित मार्गों से जाएं और चेहरे पर अच्छी तरह फिट बैठने वाला N95 मास्क पहनें।",
                    impact_metric="सांस में जाने वाले PM2.5 में 95% की कमी और डीजल के धुएं से 50% अधिक सुरक्षा।",
                    impact_explanation="मुख्य सड़कों पर गाड़ियों के साइलेंसर से निकलने वाला काला धुआं 3-5 गुना अधिक होता है। N95 मास्क के इलेक्ट्रोस्टैटिक फाइबर 0.3 माइक्रोन तक के खतरनाक कणों को रोक लेते हैं।",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="मेट्रो या रेल के साथ मिश्रित यात्रा",
                    current_practice="उच्च प्रदूषण के समय पूरी दूरी साइकिल या पैदल तय करना।",
                    recommended_swap="केवल नजदीकी मेट्रो स्टेशन तक जाएं और लंबी यात्रा मेट्रो ट्रेन से पूरी करें।",
                    impact_metric="प्रदूषित हवा के फेफड़ों में जाने की मात्रा में लगभग 65% की कमी।",
                    impact_explanation="साइकिल चलाते समय गहरी सांस लेने से फेफड़ों में 4 गुना अधिक जहरीले कण जाते हैं। मेट्रो के डिब्बों में हवा छनती है और सुरक्षित रहती है।"
                )
            )

    elif commute in [CommuteMode.TWO_WHEELER, CommuteMode.AUTO_RICKSHAW]:
        if lang == Language.EN:
            swaps.append(
                SustainableSwap(
                    title="Transition to Metro or Electric Bus Transit",
                    current_practice="Daily open-air commute on two-wheeler or open auto-rickshaw directly behind bus/truck exhaust pipes.",
                    recommended_swap="Switch primary commute to urban Metro or electric public buses (using bike/auto only for 1 km first/last mile).",
                    impact_metric="Reduces personal CO2 emissions by ~75% and slashes direct toxic roadside particulate exposure by 70%.",
                    impact_explanation="Open-cockpit commuters on two-wheelers sit directly at tailpipe exhaust height. Shifting to mass rapid transit removes single-occupancy tailpipe emissions while shielding commuter lungs.",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="N99 Anti-Pollution Mask with Dual Headband Seal",
                    current_practice="Covering mouth with a simple cloth handkerchief, cotton scarf, or surgical mask.",
                    recommended_swap="Wear a certified N95 or N99 mask with adjustable nose clip and headbands (not loose ear-loops).",
                    impact_metric="Improves particulate filtration efficiency from ~20% (cloth) to over 95%.",
                    impact_explanation="Cloth masks and scarves have loose weave pores (>20 microns) and leak around edges, failing completely against PM2.5 (<2.5 microns). N95/N99 uses meltblown electrostatic fabric.",
                )
            )
        else:
            swaps.append(
                SustainableSwap(
                    title="मेट्रो या इलेक्ट्रिक बस का उपयोग",
                    current_practice="दोपहिया या खुले ऑटो में रोजाना बसों और ट्रकों के ठीक पीछे सफर करना।",
                    recommended_swap="मुख्य सफर के लिए मेट्रो या इलेक्ट्रिक बस चुनें; बाइक/ऑटो का उपयोग केवल स्टेशन तक के लिए करें।",
                    impact_metric="व्यक्तिगत कार्बन उत्सर्जन में 75% की कमी और जहरीले धुएं के सीधे संपर्क में 70% गिरावट।",
                    impact_explanation="दोपहिया वाहन चालक सीधे गाड़ियों के साइलेंसर की ऊंचाई पर सांस लेते हैं। मास रैपिड ट्रांजिट में शिफ्ट होने से प्रदूषण भी घटता है और फेफड़े भी सुरक्षित रहते हैं।",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="कपड़े या रुमाल के बजाय N95/N99 मास्क का उपयोग",
                    current_practice="मुंह पर रुमाल, गमछा या साधारण सर्जिकल मास्क लपेटना।",
                    recommended_swap="चेहरे पर पूरी तरह सील होने वाला सर्टिफाइड N95 या N99 मास्क पहनें।",
                    impact_metric="धूल और धुएं से बचाव की क्षमता 20% (कपड़ा) से बढ़कर 95% से अधिक हो जाती है।",
                    impact_explanation="कपड़े और रुमाल के रेशे काफी चौड़े होते हैं जिनसे PM2.5 आसानी से पार हो जाता है। N95 मास्क का विशेष कपड़ा सूक्ष्म कणों को चुंबक की तरह सोख लेता है।",
                )
            )

    elif commute in [CommuteMode.CAR_AC, CommuteMode.CAR_NON_AC]:
        if lang == Language.EN:
            swaps.append(
                SustainableSwap(
                    title="Cabin Recirculation Mode & Activated Carbon Cabin Filter",
                    current_practice="Driving with fresh-air intake mode or rolling down windows in city traffic.",
                    recommended_swap="Keep AC strictly on 'Internal Recirculation' mode and install a PM2.5 activated carbon cabin filter.",
                    impact_metric="Reduces in-cabin PM2.5 by ~80% within 10 minutes of driving.",
                    impact_explanation="Fresh-air intake draws in direct exhaust fumes from the vehicle ahead. Recirculation routes cabin air through the dashboard filter, rapidly cleaning the passenger compartment.",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="Carpooling or Shift to Mass Transit 3 Days/Week",
                    current_practice="Single-occupancy car trips during peak congested traffic.",
                    recommended_swap="Coordinate workplace carpooling or switch to metro rail at least 3 days every week.",
                    impact_metric="Eliminates ~12-15 kg of personal CO2 and 40g of toxic NOx emissions weekly.",
                    impact_explanation="Idling in gridlock traffic burns up to 30% more fuel per kilometer. Fewer cars on the road reduces the urban peak-hour thermal inversion layer.",
                )
            )
        else:
            swaps.append(
                SustainableSwap(
                    title="कार एसी को 'रीसर्कुलेशन मोड' पर रखना और PM2.5 केबिन फिल्टर",
                    current_practice="ट्रैफिक में कार की खिड़की खोलना या एसी का 'फ्रेश एयर' मोड चालू रखना।",
                    recommended_swap="एसी को 'इंटरनल रीसर्कुलेशन' मोड पर रखें और कार में PM2.5 कार्बन केबिन फिल्टर लगवाएं।",
                    impact_metric="सफर शुरू होने के 10 मिनट के भीतर कार के अंदर का PM2.5 स्तर 80% तक घट जाता है।",
                    impact_explanation="फ्रेश एयर मोड बाहर की गाड़ियों का जहरीला धुआं कार के अंदर खींच लेता है। रीसर्कुलेशन मोड कार के अंदर की हवा को ही फिल्टर से साफ करता रहता है।",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="सप्ताह में 3 दिन कारपूलिंग या मेट्रो का विकल्प",
                    current_practice="अकेले कार चलाकर रोजाना पीक-ऑवर जाम में फंसना।",
                    recommended_swap="सहकर्मियों के साथ कारपूल करें या हफ्ते में कम से कम 3 दिन मेट्रो ट्रेन से सफर करें।",
                    impact_metric="प्रति सप्ताह 12-15 किलो CO2 और हानिकारक नाइट्रोजन ऑक्साइड उत्सर्जन में सीधी बचत।",
                    impact_explanation="जाम में खड़ी कार 30% अधिक ईंधन फूंकती है। सड़कों पर गाड़ियां कम होने से शहर के प्रदूषण में सामूहिक गिरावट आती है।",
                )
            )

    else:  # PUBLIC_TRANSPORT
        if lang == Language.EN:
            swaps.append(
                SustainableSwap(
                    title="N95 Respiratory Protection for First/Last Mile Transitions",
                    current_practice="Walking unmasked while changing buses or waiting on open roadside platforms.",
                    recommended_swap="Keep a reusable N95 mask in your bag for waiting platforms and transit transfers.",
                    impact_metric="Prevents 90–95% of peak transient particulate inhalation at congested transit stops.",
                    impact_explanation="Bus stops and street intersections have localized emission spikes 4x higher than ambient city background levels due to decelerating and idling diesel vehicles.",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="Electric Feeder Rickshaws / Cycles for Last-Mile",
                    current_practice="Hiring older two-stroke autorickshaws for short 1 km connections.",
                    recommended_swap="Opt for shared e-rickshaws, public bike-sharing, or pedestrian skywalks.",
                    impact_metric="Cuts last-mile localized emissions to zero.",
                    impact_explanation="Zero-emission last-mile options keep urban neighborhoods clean and encourage active physical health.",
                )
            )
        else:
            swaps.append(
                SustainableSwap(
                    title="बस स्टॉप और ट्रांजिट पर N95 मास्क की सुरक्षा",
                    current_practice="बस स्टॉप पर इंतजार करते समय या पैदल बदलते समय बिना मास्क रहना।",
                    recommended_swap="बस स्टैंड और स्टेशन के बाहर N95 मास्क पहने रखें।",
                    impact_metric="भीड़भाड़ वाले स्टॉप पर अचानक बढ़ने वाले प्रदूषण से 90-95% तक बचाव।",
                    impact_explanation="बस स्टॉप पर रुकने और चलने वाली डीजल बसों के धुएं से वहां प्रदूषण शहर के औसत से 4 गुना अधिक होता है।",
                )
            )
            swaps.append(
                SustainableSwap(
                    title="लास्ट-माइल के लिए ई-रिक्शा या पैदल पाथवे",
                    current_practice="1 किमी की छोटी दूरी के लिए पुराने पेट्रोल/डीजल ऑटो लेना।",
                    recommended_swap="ई-रिक्शा, शेयरिंग साइकिल या पैदल फुटपाथ का उपयोग करें।",
                    impact_metric="छोटी दूरी के व्यक्तिगत उत्सर्जन में 100% की कटौती।",
                    impact_explanation="शून्य-उत्सर्जन साधन मोहल्लों की हवा को स्वच्छ रखते हैं और शहर के पर्यावरण को सुधारते हैं।",
                )
            )

    # General sustainable swap for everyday household lifestyle
    if lang == Language.EN:
        swaps.append(
            SustainableSwap(
                title="Shift to Induction or Smokeless Cooking & Native Air-Purifying Plants",
                current_practice="Unventilated high-heat frying and synthetic chemical aerosol fresheners.",
                recommended_swap="Use induction cooktops with high-efficiency exhaust hoods, and place Snake Plants (Sansevieria) in bedrooms.",
                impact_metric="Reduces indoor nitrogen dioxide (NO2) by ~60% and lowers volatile organic compounds (VOCs).",
                impact_explanation="Gas stoves emit unburned methane and toxic NO2. Induction is 85% energy efficient with zero in-home combustion emissions.",
            )
        )
    else:
        swaps.append(
            SustainableSwap(
                title="इंडक्शन कुकिंग अपनाएं और स्नेक प्लांट लगाएं",
                current_practice="बिना एग्जॉस्ट के खाना पकाना और केमिकल वाले एयर फ्रेशनर छिड़कना।",
                recommended_swap="रसोई में एग्जॉस्ट के साथ इंडक्शन चूल्हा अपनाएं और बेडरूम में स्नेक प्लांट (Sansevieria) रखें।",
                impact_metric="घर के अंदर नाइट्रोजन डाइऑक्साइड (NO2) में 60% की कमी और हानिकारक VOCs से राहत।",
                impact_explanation="गैस चूल्हे से बिना जली मीथेन और NO2 गैस निकलती है। इंडक्शन से घर में कोई धुआं नहीं बनता और ऊर्जा की भी 85% बचत होती है।",
            )
        )

    return swaps


def generate_rule_advisory(
    request: AdvisoryRequest, aqi_data: AQIReading
) -> AdvisoryResponse:
    """
    Generate complete, high-quality air quality advisory using deterministic clinical rules.
    Used seamlessly as the primary fallback when Gemini API is unavailable or encounters errors.
    """
    routine = build_daily_routine(request, aqi_data)
    hacks = build_indoor_hacks(request, aqi_data)
    swaps = build_sustainable_swaps(request, aqi_data)
    now_str = datetime.datetime.now(datetime.timezone.utc).isoformat()

    return AdvisoryResponse(
        city=request.city,
        aqi=aqi_data.us_aqi,
        pm2_5=aqi_data.pm2_5,
        category=aqi_data.category.value,
        category_hi=aqi_data.category_hi,
        color_hex=aqi_data.color_hex,
        source="rule_engine",
        language=request.language,
        daily_routine=routine,
        indoor_hacks=hacks,
        sustainable_swaps=swaps,
        generated_at=now_str,
    )
