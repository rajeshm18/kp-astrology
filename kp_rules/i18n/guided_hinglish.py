"""The guided reading - HINGLISH (Hindi in Roman script). EDIT FREELY (keep the {placeholders})."""

AND = " aur "
TITLES = {"short": "Seedha jawab", "when": "Kab", "tension": "Aapki kundali asal mein kya keh rahi hai",
          "do": "Aap kya kar sakte hain", "more": "Aur bhi bahut kuch hai"}
NOUN = {"career": "career mein tarakki", "job_change": "naukri badalne", "promotion": "promotion",
        "salary_increase": "salary badhne", "job_loss": "naukri jaane", "government_job": "sarkari naukri",
        "business_start": "apna business shuru karne", "marriage": "shaadi", "divorce": "talaak ya alag hone",
        "love_relationship": "pyaar ka rishta", "second_marriage": "doosri shaadi", "health_good": "achhi sehat",
        "disease": "koi bimari", "surgery": "operation", "recovery": "theek hone", "longevity_threat": "jaan ka khatra",
        "wealth": "dhan badhne", "property_purchase": "ghar ya property lene", "property_sale": "property bechne",
        "loan_approval": "loan milne", "foreign_travel": "videsh yatra", "foreign_settlement": "videsh mein basne",
        "education": "padhai mein safalta", "exam_pass": "exam mein safalta", "childbirth": "santan sukh",
        "childbirth_female": "santan sukh", "childbirth_male": "santan sukh", "legal_victory": "case jeetne",
        "legal_defeat": "case haarne", "vehicle_purchase": "nayi gaadi", "spiritual_progress": "aadhyatmik unnati"}
SHORT = {
    "YES": ["{name}, yeh aapki kundali ke saaf jawabon mein se ek hai: {matter} pakke taur par likha hai. Sawaal yeh "
            "nahi ki hoga ya nahi, balki kab — aur kundali iske baare mein saaf batati hai.",
            "Pehle achhi khabar, {name}. Aapki kundali is par jhijhakti nahi: {matter} saaf likha hai.",
            "{name}, kuch sawaalon ka jawab 'shayad' hota hai. Iska jawab haan hai — {matter} ko kundali ka poora "
            "saath hai."],
    "CONDITIONAL_LEAN_YES": [
        "{name}, aapki kundali {matter} ke liye haan kehti hai — par yeh aisi haan hai jo aapse kuch maangti hai. "
        "Vaada hai; kuch shartein hain, aur unhe jaanna aadha kaam hai.",
        "{matter} ka darwaza khula hai, {name}, bas poora nahi. Kundali mein iske paksh mein zyada hai, khilaaf kam.",
        "{name}, ise aisi hari batti samjhiye jismein speed limit hai: {matter} ki sambhavna hai, bas jaldbaazi "
        "na ho."],
    "CONDITIONAL_BALANCED": [
        "{name}, yeh aapki kundali ke barabari wale sawaalon mein se ek hai. {matter} ke paksh aur virodh mein lagbhag "
        "barabar hai — isliye yahan aapke kadam aam se zyada maayne rakhte hain.",
        "{name}, aapki kundali ne {matter} par abhi koi paksh nahi liya. Yeh 'na' nahi hai; baat abhi tauli ja rahi "
        "hai.",
        "{name}, {matter} par kundali beech mein khadi hai. Koi paksh jeeta nahi, isliye aapke kadam ka asar hai."],
    "CONDITIONAL_LEAN_NO": [
        "Is par seedhi baat karte hain, {name}: abhi aapki kundali {matter} par ruki hui hai. Iske khilaaf zyada hai, "
        "paksh mein kam.",
        "Shayad yeh woh jawab nahi jiski aapko ummeed thi, {name}. Abhi ki haalat mein {matter} mushkil hai — aur "
        "kyun, yeh jaanna kaam aata hai.",
        "{name}, aapki kundali {matter} ko lekar saavdhaan hai. Abhi palda doosri taraf hai."],
    "CONDITIONAL_NEGATIVE": [
        "{name}, aapki kundali is par imaandaar hai: {matter} woh nahi jiska vaada woh karti hai. Sunna mushkil hai, "
        "par isse pata chalta hai ki apni umeed aur oorja kahan na lagayein — aur kahan lagayein.",
        "Kuch darwaze kundali band rakhti hai, {name}, aur {matter} unmein se ek hai. Ab zaroori yeh hai ki kaun se "
        "darwaze khule hain.",
        "{name}, seedhi baat yeh hai ki kundali {matter} se door le jaati hai. Intezaar karne se behtar hai ise saaf "
        "jaan lena."],
    "NO": [
        "{name}, aapki kundali is par imaandaar hai: {matter} woh nahi jiska vaada woh karti hai. Sunna mushkil hai, "
        "par isse pata chalta hai ki apni umeed aur oorja kahan na lagayein — aur kahan lagayein.",
        "Kuch darwaze kundali band rakhti hai, {name}, aur {matter} unmein se ek hai. Ab zaroori yeh hai ki kaun se "
        "darwaze khule hain.",
        "{name}, seedhi baat yeh hai ki kundali mein {matter} nahi dikhta. Intezaar karne se behtar hai ise saaf jaan "
        "lena."],
}
SHORT_UNWANTED = {
    "YES": ["{name}, ise shaant mann se lena hoga: aapki kundali mein {matter} saaf dikhta hai. Pehle se jaanna faayda "
            "hai — taiyaari ka samay milta hai.",
            "{name}, main ise ghuma-phira kar nahi kahunga: {matter} kundali mein saaf hai. Pehle se pata ho to iska "
            "saamna taiyaari se ho sakta hai.",
            "Kundali is par saaf hai, {name}: {matter} ke sanket hain. Achhi baat yeh hai ki aap pehle se taiyaar reh "
            "sakte hain."],
    "CONDITIONAL_LEAN_YES": [
        "{name}, aapki kundali {matter} ki taraf jhukti hai — abhi tay nahi, par shaanti se taiyaari karne layak.",
        "Kundali {matter} ki taraf thodi jhuki hai, {name}. Darne ki baat nahi, samajhdaari se dhyan rakhne ki baat hai.",
        "{name}, kundali mein {matter} ki taraf jhukaav hai. Ise ghabrahat nahi, taiyaari ka ishaara maaniye."],
    "CONDITIONAL_BALANCED": [
        "{name}, {matter} par aapki kundali barabar hai. Dhyan aur achhi aadatein palda aapki taraf kar sakti hain.",
        "{name}, kundali ne {matter} par faisla nahi kiya. Is beech aap jo karte hain, woh maayne rakhta hai.",
        "{name}, yeh barabari ka maamla hai. Koi paksh jeeta nahi, isliye samajhdaari ka asar hai."],
    "CONDITIONAL_LEAN_NO": [
        "Thodi tasalli, {name}: abhi ki haalat mein kundali mein {matter} mushkil hai.",
        "{name}, aapki kundali {matter} se door jhukti hai. Yeh tasalli wala palda hai.",
        "Is par achhi khabar, {name}: kundali {matter} ki taraf nahi jhukti."],
    "CONDITIONAL_NEGATIVE": [
        "{name}, tasalli ka jawab hai: aapki kundali {matter} se door le jaati hai.",
        "Is par chain se rahiye, {name}. Kundali {matter} ki taraf nahi jhukti.",
        "{name}, tasalli ki baat yeh hai ki kundali mein {matter} bahut kam dikhta hai."],
    "NO": [
        "{name}, tasalli ka jawab hai: aapki kundali mein {matter} nahi dikhta.",
        "Is par chain se rahiye, {name}. Kundali mein {matter} ka koi sanket nahi.",
        "{name}, tasalli ki baat yeh hai ki kundali {matter} ka koi ishaara nahi deti."],
}
LINE = {
    "YES_dated": "Hoga ya nahi nahi — kab: {when}.", "YES": "Saaf haan — ab baat taiyaari ki hai.",
    "CONDITIONAL_LEAN_YES_dated": "Sambhavna achhi, bas jaldbaazi nahi — sabse achha samay: {when}.",
    "CONDITIONAL_LEAN_YES": "Sambhavna achhi, bas jaldbaazi nahi.",
    "CONDITIONAL_BALANCED": "Abhi tauli ja rahi hai — aur aapke faisle maayne rakhte hain.",
    "CONDITIONAL_LEAN_NO": "Abhi iska samay nahi — kyun, yeh jaaniye aur uske hisaab se yojana banaiye.",
    "CONDITIONAL_NEGATIVE": "Yeh darwaza nahi — par doosre khule hain.", "NO": "Yeh darwaza nahi — par doosre khule hain.",
    "U_YES": "Taiyaar rahiye, daariye nahi.", "U_CONDITIONAL_LEAN_YES": "Shaanti se taiyaari — dhyan farak laata hai.",
    "U_CONDITIONAL_BALANCED": "Tay nahi — achha dhyan palda badal sakta hai.",
    "U_CONDITIONAL_LEAN_NO": "Tasalli: abhi ki haalat mein mushkil.", "U_CONDITIONAL_NEGATIVE": "Tasalli: kundali isse door le jaati hai.",
    "U_NO": "Tasalli: kundali mein yeh nahi dikhta.",
}
WHEN = {
    "road": ["Raasta kuch aisa dikhta hai.", "Aage ka raasta teen kadmon mein samjhiye.", "Raaste ki tasveer yeh hai."],
    "ready": ["Abhi se {start} tak cheezein ho nahi rahi, taiyaar ho rahi hain.",
              "{start} tak yeh taiyaari ka samay hai, nateeje ka nahi.",
              "Abhi se {start} tak zameen taiyaar ho rahi hai."],
    "running": ["Aapka sabse mazboot samay shuru ho chuka hai: {when}.", "Aap pehle se apne sabse achhe samay mein hain: {when}.",
                "Sahayak samay shuru ho gaya hai: {when}."],
    "main": ["Phir aata hai aapka sabse mazboot samay: {when}.", "Uske baad sabse mazboot samay khulta hai: {when}.",
             "Phir woh samay aata hai jo sabse zyada maayne rakhta hai: {when}."],
    "circle": ["Calendar par ek samay gol karna ho to woh hai {when}.", "Agar ek hi samay chunna ho to {when} chuniye.",
               "Usmein sabse khaas hissa hai {when}."],
    "secondary": ["Ek chhota mauka {when} bhi hai — kaam ka, par mukhya nahi.",
                  "{when} ek chhota mauka aata hai — upyogi, par mukhya nahi.",
                  "{when} bhi ek chhota par asli mauka aata hai."],
    "care_main": ["Agar kisi samay saavdhaan rehna ho to woh hai {when}.", "Sabse zyada dhyan ka samay hai {when}.",
                  "{when} sabse zyada saavdhaani rakhiye."],
    "none_weighed": ["Is par imaandaari se koi tareekh gol nahi ki ja sakti. KP mein tareekh tabhi di jaati hai jab vaada "
                     "saaf ho, aur yahan baat abhi tauli ja rahi hai.",
                     "Abhi gol karne ko koi tareekh nahi. Tareekh saaf vaade ke saath aati hai, aur yeh abhi palde mein hai.",
                     "Yahan imaandaari se koi tareekh nahi di ja sakti: vaada abhi tauli ja raha hai."],
    "none_no": ["Is par imaandaari se koi tareekh gol nahi ki ja sakti. KP mein tareekh tabhi di jaati hai jab vaada saaf "
                "ho, aur yahan vaada hai hi nahi.",
                "Gol karne ko koi tareekh nahi. Tareekh saaf vaade ke saath aati hai, aur yahan vaada nahi hai.",
                "Yahan koi imaandaar tareekh nahi di ja sakti, kyunki vaada hi nahi hai."],
    "outside": ["Aapke poochhe saalon mein koi khaas samay nahi; sabse nazdeek {when} hai.",
                "Poochhe gaye saalon mein koi mazboot samay nahi; sabse nazdeek {when} hai.",
                "Un saalon mein koi mazboot samay nahi; {when} ki taraf dekhiye."],
    "none_later": ["Aage ke saalon mein iske liye koi khaas samay nahi dikhta.", "Aage koi khaas samay nahi ubharta.",
                   "Aane wale saalon mein iske liye koi khaas samay nahi."],
    "coverage": ["Poochha gaya samay kundali ke dasha-chakra se bahar hai, isliye tareekh nahi di ja sakti.",
                 "Woh samay kundali ke chakra se bahar hai, isliye tareekh nahi.",
                 "Tareekh nahi di ja sakti: poochha samay chakra se bahar hai."],
}
TENSION = {
    "for": ["Yahan do taaqatein kaam kar rahi hain. Aapke paksh mein: {a}.", "Do cheezein khel mein hain. Aapki taraf: {a}.",
            "Ise rassa-kashi samjhiye. Aapki taraf kheench rahe hain: {a}."],
    "for_unwanted": ["Yahan do taaqatein kaam kar rahi hain. Iski taraf le jaane wale: {a}.",
                     "Do cheezein khel mein hain. Iski taraf dhakelne wale: {a}.",
                     "Ise rassa-kashi samjhiye. Iski taraf kheench rahe hain: {a}."],
    "against": ["Doosri taraf kheench rahe hain: {b}.", "Doosri taraf: {b}.", "Iske khilaaf: {b}."],
    "against_unwanted": ["Ise rok rahe hain: {b}.", "Iske khilaaf: {b}.", "Doosri taraf: {b}."],
    "nothing_against": ["Kundali mein kuch bhi iske khilaaf nahi kheenchta.", "Doosri taraf koi nahi kheenchta.",
                        "Kundali mein koi taaqat iske khilaaf nahi."],
    "nothing_for": ["Kundali mein iske paksh mein kam hai.", "Iske paksh mein zyada kuch nahi.", "Iske paksh mein bahut kam hai."],
    "bal.YES": ["Pehli taaqat kaafi zyada mazboot hai.", "Pehli saaf jeet rahi hai.", "Pehli taraf kahin zyada mazboot hai."],
    "bal.CONDITIONAL_LEAN_YES": ["Pehli aage hai, par doosri batati hai ki raaste mein deri kyun ho sakti hai.",
                                 "Pehli aage hai, aur doosri raaste ki dheemi chaal samjhati hai.",
                                 "Pehli ka palda bhaari hai; doosri ki wajah se dhairya kaam aata hai."],
    "bal.CONDITIONAL_BALANCED": ["Abhi koi nahi jeeta.", "Dono abhi barabar hain.", "Abhi koi paksh aage nahi."],
    "bal.CONDITIONAL_LEAN_NO": ["Abhi doosri taaqat zyada mazboot hai.", "Abhi doosra palda bhaari hai.",
                                "Abhi doosri taraf ka zor zyada hai."],
    "bal.CONDITIONAL_NEGATIVE": ["Abhi doosri taaqat kahin zyada mazboot hai.", "Doosra palda saaf bhaari hai.",
                                 "Doosri taraf kaafi bhaari hai."],
    "bal.NO": ["Doosri taaqat saaf taur par mazboot hai.", "Doosri taraf faisla karti hai.", "Doosri pehli par bhaari hai."],
}
THEME = {1: "aapki apni lagan", 2: "aapki bachat", 3: "aapki apni pehal", 4: "ghar ka sukoon", 5: "rachnaatmakta", 6: "lagaataar mehnat", 7: "doosre log", 8: "achanak badlaav", 9: "kismat", 10: "aapka maan-samman", 11: "ichchhaon ka poora hona", 12: "kharche"}
THEME_CTX = {
    "career": {1: "aapka apna swatantra mizaaj", 3: "badlaav ki chaah", 4: "pad mein thehraav", 5: "kaam se break",
               6: "aapki mehnat", 8: "kaam mein jhatke", 9: "seniors ka saath", 10: "kaam mein pehchaan",
               11: "mehnat ka inaam", 12: "aage badh jaane ki kheench"},
    "relationship": {1: "aapki aazaadi", 2: "parivaar ka aashirvaad", 6: "matbhed", 7: "rishta khud",
                     10: "door le jaane wali zimmedaariyan", 11: "dil ki ichchha", 12: "doori ki kheench"},
    "money": {2: "aapki bachat", 5: "jokhim bhare daanv", 6: "kaam ki kamaai", 8: "achanak nuksaan", 11: "lagaataar laabh",
              12: "kharche"},
    "property": {3: "bechna aur transfer", 4: "apna ghar", 5: "property haath se jaana", 10: "doosri zimmedaariyan",
                 11: "ichchha ka poora hona", 12: "lagne wala paisa"},
    "travel": {1: "jahan hain wahin rehna", 3: "aana-jaana", 4: "ghar ki jadein", 9: "lambi yatraayein",
               11: "ghar ke rishte", 12: "door ke desh"},
    "health": {1: "shareer ki apni taaqat", 5: "raahat", 6: "bimari", 8: "lambi pareshani", 11: "theek hona",
               12: "hospital mein rehna"},
    "education": {3: "padhai mein break", 4: "lagaataar padhai", 8: "padhai ki rukawatein", 9: "uchch shiksha",
                  11: "safalta", 12: "bekaar mehnat"},
    "children": {2: "badhta parivaar", 5: "santan", 8: "jatiltaayein", 11: "ichchha ka poora hona", 12: "deri aur tanaav"},
    "loan": {2: "aapki aarthik sthiti", 5: "radd hone ka darr", 6: "udhaar khud", 8: "adchanein", 11: "zaroorat ka poora hona", 12: "nuksaan"},
    "legal": {1: "aapki apni taaqat", 2: "aapke saadhan", 3: "aapki koshish", 6: "virodhiyon par jeet", 7: "doosra paksh", 8: "pareshani", 10: "adhikaariyon ki kripa", 11: "safalta", 12: "nuksaan"},
    "spiritual": {5: "bhakti", 9: "margdarshan", 12: "shaant ekaant"},
    "longevity": {1: "aapki jeevan-shakti", 2: "sehat ka nazuk samay", 3: "andar ki taaqat", 7: "sehat ka nazuk samay", 8: "aayu", 12: "ek chakra ka ant"},
}
DO = {
    "career": ["Is mahine apni skills nikhaariye aur apne field mein ek naya sampark banaiye.",
               "Jo role sach mein chahiye unki chhoti list rakhiye, taaki mauka aate hi kadam utha sakein."],
    "relationship": ["Parivaar aur doston ko bataiye ki aap sahi rishte ke liye khule hain.",
                     "Zaroori baaton mein zabardasti faisla na karke unhe samay dijiye."],
    "health": ["Ek routine check-up book kijiye aur use nibhaiye.", "Neend aur aaram ka khayal rakhiye — yahan inka bada asar hai."],
    "money": ["Apni bachat aur kaagzaat theek kijiye.", "Tasveer saaf hone tak jokhim bhare vaadon se bachiye."],
    "property": ["Paise ka intezaam taiyaar rakhiye — bachat, loan ke kaagaz, budget.",
                 "Pehle offer par jaldbaazi na kijiye; kam se kam do ki tulna kijiye."],
    "travel": ["Passport aur kaagzaat taiyaar rakhiye.", "Tareekh pakki karne se pehle kharche ki yojana banaiye."],
    "education": ["Padhai ki niyamit routine banaiye aur nibhaiye.", "Kisi teacher ya mentor se samay rehte salah lijiye."],
    "children": ["Apni sehat ka khayal rakhiye aur doctor ki salah maaniye.", "Is prakriya mein dhairya rakhiye."],
    "legal": ["Saare kaagzaat ek file mein rakhiye.", "Vakil ki salah dhyan se maaniye."],
    "loan": ["Aamdani ke records aur kaagzaat taiyaar rakhiye.", "Sign karne se pehle har shart padhiye."],
    "spiritual": ["Roz thoda shaant samay rakhiye.", "Ek saral abhyaas chuniye aur use nibhaiye."],
    "longevity": ["Niyamit check-up karwaiye.", "Doctor ki salah dhyan se maaniye."],
    None: ["Apni yojanaayein vyavaharik aur lachili rakhiye.", "Ek-ek kadam soch kar uthaiye."],
    "NEG": ["Apni oorja wahan lagaiye jahan kundali zyada khuli hai — neeche ke sawaal batate hain kahan.",
            "{matter} ko baad mein dobara dekhne ki baat rakhiye, abhi uspar yojana mat banaiye."],
    "UNWANTED_POS": ["Samajhdaari se taiyaari kijiye: kaagzaat, bachat aur sahara theek rakhiye.",
                     "Ise chinta nahi, shaant dhyan ki wajah maaniye."],
}
MORE = {
    "lead": ["Aapki kundali {category} ke baare mein aur bhi kehti hai. Chhe jude sawaalon mein se {n_clear} ka saaf jawab "
             "intezaar kar raha hai aur {n_dated} ke saath tareekhein hain. Ek chuniye.",
             "{category} par kundali mein aur bhi hai. Neeche ke chhe sawaalon mein se {n_clear} ka saaf jawab hai aur "
             "{n_dated} tareekhon ke saath aate hain. Ek chuniye.",
             "Kundali {category} par aage bhi batati hai. Chhe sawaalon mein se {n_clear} ka saaf jawab hai aur {n_dated} "
             "ke saath tareekhein. Ek chuniye."],
    "lead_dated": "Aapki kundali {category} ke baare mein aur bhi kehti hai. Chhe jude sawaalon mein se {n_dated} ke saath tareekhein hain. Ek chuniye.",
    "lead_clear": "Aapki kundali {category} ke baare mein aur bhi kehti hai. Chhe jude sawaalon mein se {n_clear} ka saaf jawab intezaar kar raha hai. Ek chuniye.",
    "lead_plain": "Aapki kundali {category} ke baare mein aur bhi kehti hai. Neeche se ek sawaal chuniye.",
    "tag.clear": "Saaf jawab intezaar mein", "tag.dated": "Ismein tareekhein hain", "tag.balanced": "Barabari ka — kyun, dekhiye",
    "tag.caution": "Ek imaandaar saavdhaani", "tag.story": "Ismein ek kahani hai", "tag.overview": "Poori tasveer",
}
AREA = {
    "health": ("Sehat", "aapki sehat", "kundali aapki sehat ke baare mein kya kehti hai?"),
    "money": ("Paisa", "paisa aur aamdani", "kundali aapki aamdani ke baare mein kya kehti hai?"),
    "home": ("Ghar aur property", "aapke ghar aur property", "apne ghar ke baare mein kundali kya kehti hai?"),
    "children": ("Santan aur padhai", "santan aur padhai", "padhai aur santan ke baare mein kundali kya kehti hai?"),
    "marriage": ("Shaadi aur rishte", "shaadi aur rishte", "shaadi ke baare mein kundali kya kehti hai?"),
    "career": ("Career", "aapke career", "aapke kaam ke baare mein kundali kya kehti hai?"),
    "gains": ("Laabh aur ichchhaayein", "laabh aur ichchhaayein", "aapke laabh ke baare mein kundali kya kehti hai?"),
    "travel": ("Videsh yatra", "videsh yatra aur videsh ka jeevan", "videsh jaane ke baare mein kundali kya kehti hai?"),
    "family": ("Parivaar", "aapke parivaar", "aapke apnon ke baare mein kundali kya kehti hai?"),
    "spirit": ("Aadhyatm", "aapke aantarik jeevan", "aapki aantarik unnati ke baare mein kundali kya kehti hai?"),
}
TRACK = {"count": "Aap apne jeevan ke {total} mein se {n} kshetra dekh chuke hain.", "next": "Aage: {area} — {invite}",
         "all": "Aap har kshetra dekh chuke hain. Kisi ko bhi aaj se dobara poochh sakte hain.",
         "title": "Ab tak ka aapka paath", "opener": "Aaj aapke mann mein kya hai, {name}?",
         "opener_noname": "Aaj aapke mann mein kya hai?", "start": "Yeh poochhiye"}
