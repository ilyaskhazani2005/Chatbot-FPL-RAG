#!/usr/bin/env python3
"""Génère le corpus administratif FPL (9 PDF : 3 FR, 3 AR, 3 EN) calibré pour le moteur RAG."""
from __future__ import annotations

import argparse
import json
import re
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path

from fpdf import FPDF
from pypdf import PdfReader

try:
    from fpdf.bidi import BidiParagraph
    from fpdf.enums import TextDirection
    HAS_BIDI = True
except ImportError:
    HAS_BIDI = False

warnings.filterwarnings("ignore", category=UserWarning, module="fpdf")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
VISUAL_DIR = BASE_DIR / "docs_visual"
MANIFEST_PATH = BASE_DIR / "corpus_manifest.json"

MIN_BLOCK_CHARS = 350
MAX_BLOCK_CHARS = 520
CHUNK_CHARS = 600
CHUNK_OVERLAP_WORDS = 12

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\tahoma.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
]


@dataclass(frozen=True)
class Block:
    topic: str
    title: str
    body: str

    @property
    def text(self) -> str:
        return f"{self.title} {self.body}"


@dataclass(frozen=True)
class Doc:
    filename: str
    lang: str
    blocks: tuple[Block, ...]


FR_1 = Doc("01_FR_Inscription_Stage_Transfert_FPL.pdf", "FR", (
    Block("inscription_nouveaux",
          "Inscription administrative des nouveaux bacheliers à la FPL",
          "Les nouveaux bacheliers effectuent d'abord une pré-inscription en ligne sur le portail de "
          "l'Université Abdelmalek Essaâdi, puis déposent leur dossier physique à la scolarité de la Faculté "
          "Polydisciplinaire de Larache entre le 1er et le 15 septembre. Le dossier comprend : le baccalauréat "
          "original et 2 copies légalisées, 2 copies de la CIN, 4 photos d'identité et le reçu de l'assurance étudiante."),
    Block("reinscription",
          "Réinscription des étudiants en S3, S5 et en Master",
          "Les étudiants qui poursuivent leur cursus (S3, S5 et Master) renouvellent leur inscription en ligne via "
          "l'Espace Numérique de Travail (ENT) avant le 30 septembre. La réinscription suppose la validation du "
          "semestre précédent ou l'autorisation de redoubler. Après validation en ligne, l'étudiant imprime sa fiche "
          "de réinscription et la dépose à la scolarité pour obtenir sa carte d'étudiant mise à jour."),
    Block("duplicata_carte",
          "Duplicata de la carte d'étudiant en cas de perte ou de vol",
          "En cas de perte ou de vol de la carte d'étudiant, l'étudiant dépose à la scolarité de la FPL une demande de "
          "duplicata accompagnée de la déclaration de perte, d'une copie de la CIN et de 2 photos d'identité. En cas "
          "de vol, une copie du procès-verbal de police est exigée. Le duplicata est remis sous 5 jours ouvrables. "
          "La carte reste obligatoire pour accéder aux examens."),
    Block("transfert",
          "Transfert universitaire et changement de filière",
          "Le transfert vers ou depuis un autre établissement universitaire et le changement de filière se demandent "
          "par écrit auprès du Doyen avant la fin septembre. Le dossier contient une lettre de motivation, le relevé "
          "de notes, l'attestation de réussite, une copie de la CIN et l'accord de l'établissement d'accueil. Une "
          "commission pédagogique étudie chaque demande selon les places disponibles et affiche sa décision."),
    Block("stage_conditions",
          "Convention de stage et PFE : conditions d'éligibilité",
          "La convention de stage ou de projet de fin d'études (PFE) est ouverte aux étudiants régulièrement inscrits "
          "en 3e année de licence (S5/S6) et en Master, qui disposent de l'accord écrit d'un organisme d'accueil. "
          "Le sujet du stage doit être validé par le coordonnateur de la filière. Aucun stage ne peut débuter sans "
          "convention signée par toutes les parties."),
    Block("stage_pieces",
          "Convention de stage : pièces exigées et délai de dépôt",
          "Le dossier de convention de stage doit être déposé au moins 10 jours avant le début du stage. Il comprend "
          "3 exemplaires de la convention signés par l'étudiant et l'organisme d'accueil, l'attestation d'assurance "
          "responsabilité civile, puis les signatures du coordonnateur de la filière et du Doyen de la FPL. Un "
          "exemplaire signé est remis à l'étudiant."),
))

FR_2 = Doc("02_FR_Attestations_Examens_FPL.pdf", "FR", (
    Block("attestation_scolarite",
          "Attestation de scolarité : délai et retrait",
          "L'attestation de scolarité se demande via l'Espace Numérique de Travail (ENT) de la FPL. Elle est prête "
          "sous 24 à 48 heures ouvrables. L'étudiant la retire au guichet de la scolarité en présentant sa carte "
          "d'étudiant ou sa CIN. Il faut être régulièrement inscrit pour l'année universitaire en cours. La demande "
          "peut être renouvelée autant de fois que nécessaire."),
    Block("releve_notes",
          "Relevé de notes : conditions de délivrance",
          "Le relevé de notes est délivré après la publication officielle des résultats de la session normale ou de "
          "la session de rattrapage. L'étudiant dépose le formulaire de demande avec une copie de sa carte d'étudiant. "
          "Le relevé est remis uniquement à l'intéressé ; un tiers doit présenter une procuration légalisée ainsi que "
          "sa propre CIN. Le d?lai de d?livrance est de 48 heures ouvrables."),
    Block("retrait_diplome",
          "Retrait du diplôme de licence ou de master et attestation de réussite",
          "Le diplôme se retire au service des diplômes de la FPL après la délibération finale et la signature du "
          "jury. Le lauréat présente sa CIN originale et la copie du récépissé de demande. En attendant le diplôme, "
          "une attestation de réussite est délivrée sur demande à la scolarité. Le retrait par un tiers exige une "
          "procuration légalisée."),
    Block("validation_module",
          "Règlement des examens : validation d'un module",
          "Un module est validé lorsque l'étudiant obtient une note supérieure ou égale à 10/20. La note du module "
          "est la moyenne de ses éléments pondérés par leurs coefficients. Un module validé est acquis définitivement "
          "et ne peut plus être repassé. Les résultats sont affichés à la FPL et publiés sur l'ENT après la "
          "délibération du jury."),
    Block("compensation",
          "Compensation entre modules et validation du semestre",
          "Le semestre est validé par compensation lorsque la moyenne générale des modules est supérieure ou égale "
          "à 10/20, à condition qu'aucune note ne soit inférieure à 05/20. Une seule note inférieure à 05/20 bloque "
          "la compensation : le module concerné doit alors être repassé en session de rattrapage. Les modules "
          "validés par compensation sont acquis avec leurs crédits."),
    Block("rattrapage",
          "Session de rattrapage : modules concernés et calendrier",
          "La session de rattrapage est organisée après la session normale pour les modules non validés. L'étudiant "
          "repasse uniquement les modules dont la note est inférieure à 10/20. La note obtenue au rattrapage remplace "
          "celle de la session normale pour le module concerné. Le calendrier des épreuves est affiché à la FPL et "
          "sur l'ENT au moins 7 jours avant le début de la session."),
    Block("absence_examen",
          "Justification d'une absence à l'examen : certificat médical sous 48 heures",
          "Toute absence à un examen doit être justifiée. L'étudiant dépose un certificat médical à la scolarité "
          "dans un délai de 48 heures après l'épreuve. Si l'absence est justifiée, l'étudiant conserve le droit de "
          "passer la session de rattrapage. Sans justificatif remis dans ce délai, la note zéro est attribuée à "
          "l'épreuve manquée."),
    Block("discipline_examen",
          "Discipline en salle d'examen : retard, carte d'étudiant et fraude",
          "L'accès à la salle d'examen est refusé après 15 minutes de retard. L'étudiant doit présenter sa carte "
          "d'étudiant ou sa CIN. Les téléphones portables doivent être éteints et rangés. Toute tentative de fraude "
          "entraîne l'annulation de l'épreuve et la saisine du conseil de discipline de la FPL."),
))

FR_3 = Doc("03_FR_Bourse_AMO_Contacts_FPL.pdf", "FR", (
    Block("minhaty_eligibilite",
          "Bourse universitaire Minhaty : conditions d'éligibilité",
          "La bourse universitaire se demande en ligne sur la plateforme Minhaty avec le numéro Massar, la CIN et "
          "l'inscription au Registre social unifié (RSU). Le dépôt de la demande ne garantit pas l'octroi de la "
          "bourse : l'attribution dépend des critères sociaux fixés par le ministère. Le boursier doit s'inscrire "
          "chaque année à la FPL pour conserver son droit."),
    Block("minhaty_redoublement",
          "Bourse et redoublement : la demi-bourse",
          "En cas de redoublement d'une année universitaire, la bourse Minhaty est réduite de moitié : c'est la "
          "demi-bourse. Elle est rétablie en totalité dès que l'étudiant valide son année. Le boursier doit renouveler "
          "son inscription administrative et pédagogique chaque année. L'étudiant qui passe au cycle suivant "
          "conserve son droit à la bourse sous réserve de réussite."),
    Block("minhaty_reclamation",
          "Réclamation pour retard de paiement de la bourse : dossier à fournir",
          "Pour réclamer un retard de versement de la bourse, l'étudiant dépose au bureau des bourses de la FPL un "
          "dossier contenant une copie de la CIN, l'attestation de scolarité et un relevé d'identité bancaire (RIB). "
          "Le numéro de la demande de bourse doit figurer dans la réclamation, transmise à l'ONOUSC, l'office "
          "national des œuvres universitaires sociales et culturelles. L'étudiant conserve le récépissé de dépôt."),
    Block("amo",
          "Couverture santé des étudiants : AMO étudiant",
          "Les étudiants de l'enseignement supérieur bénéficient de l'assurance maladie obligatoire de base (AMO "
          "étudiant). L'inscription se fait en ligne sur le portail de la CNSS avec la CIN et le numéro Massar, "
          "après l'inscription administrative à la FPL. La couverture est valable pendant la durée des études. "
          "L'étudiant déjà couvert par un parent n'a pas à s'inscrire une seconde fois."),
    Block("horaires",
          "Horaires des guichets de la scolarité de la FPL",
          "Le guichet de la scolarité de la FPL est ouvert du lundi au vendredi, de 9h00 à 12h00 et de 14h30 à 16h30. "
          "Il est fermé le samedi, le dimanche et les jours fériés. Ces horaires sont indicatifs : ils peuvent évoluer "
          "pendant les périodes d'inscription et d'examens et sont affichés à l'entrée du bureau de la scolarité."),
    Block("contacts",
          "Contacts officiels de la Faculté Polydisciplinaire de Larache",
          "Faculté Polydisciplinaire de Larache, Université Abdelmalek Essaâdi. Adresse postale : B.P 745, Poste "
          "Principale, Larache 92004. Téléphone : +212 5 39 52 39 60. Site web : www.fpl.ma. Pour toute demande "
          "de document, présentez-vous au guichet de la scolarité muni de votre carte d'étudiant ou de votre CIN."),
))

AR_1 = Doc("04_AR_Inscription_Attestations_FPL.pdf", "AR", (
    Block("inscription_nouveaux",
          "التسجيل الإداري للطلبة الجدد بالكلية متعددة التخصصات بالعرائش",
          "يقوم الحاصلون الجدد على الباكالوريا بالتسجيل المسبق عبر الإنترنت في بوابة جامعة عبد المالك السعدي، ثم "
          "يودعون ملفهم الورقي بمصلحة الشؤون الطلابية بالكلية ما بين فاتح شتنبر وخامس عشر منه. يتكون الملف من أصل "
          "شهادة الباكالوريا ونسختين مصادق عليهما، ونسختين من بطاقة التعريف الوطنية، وأربع صور شمسية، ووصل التأمين "
          "الخاص بالطلبة."),
    Block("reinscription",
          "إعادة التسجيل للطلبة في الفصلين الثالث والخامس وفي سلك الماستر",
          "يجدد الطلبة الذين يتابعون دراستهم في الفصل الثالث والفصل الخامس وسلك الماستر تسجيلهم عبر الإنترنت من "
          "خلال الفضاء الرقمي للطالب قبل نهاية شهر شتنبر. تشترط إعادة التسجيل استيفاء الفصل السابق أو الترخيص "
          "بإعادة السنة. بعد المصادقة الإلكترونية يطبع الطالب استمارة إعادة التسجيل ويودعها بمصلحة الشؤون الطلابية "
          "للحصول على بطاقة الطالب المحينة."),
    Block("attestation_scolarite",
          "شهادة التسجيل : الأجل وكيفية السحب",
          "تطلب شهادة التسجيل عبر الفضاء الرقمي للطالب الخاص بالكلية، وتنجز في أجل أربع وعشرين إلى ثماني وأربعين "
          "ساعة من أيام العمل. تسحب الشهادة من شباك مصلحة الشؤون الطلابية مع الإدلاء ببطاقة الطالب أو ببطاقة "
          "التعريف الوطنية. يشترط أن يكون الطالب مسجلا بصفة قانونية في السنة الجامعية الجارية، ويمكن تجديد الطلب "
          "كلما دعت الحاجة إلى ذلك."),
    Block("releve_notes",
          "كشف النقط : شروط التسليم",
          "يسلم كشف النقط بعد الإعلان الرسمي عن نتائج الدورة العادية أو الدورة الاستدراكية. الوثائق المطلوبة هي "
          "استمارة الطلب ونسخة من بطاقة الطالب. لا يسلم كشف النقط لأي شخص آخر غير الطالب إلا بوكالة مصادق عليها "
          "مرفقة بنسخة من بطاقة التعريف الوطنية للوكيل. يسلم الكشف بمصلحة الشؤون الطلابية داخل أجل ثماني وأربعين "
          "ساعة من أيام العمل بعد تقديم الطلب."),
    Block("duplicata_carte",
          "نسخة ثانية من بطاقة الطالب عند الضياع أو السرقة",
          "في حالة ضياع بطاقة الطالب أو سرقتها يودع الطالب بمصلحة الشؤون الطلابية بالكلية طلب نسخة ثانية مرفقا "
          "بتصريح بالضياع ونسخة من بطاقة التعريف الوطنية وصورتين شمسيتين. وفي حالة السرقة يطلب الإدلاء بنسخة من "
          "محضر الشرطة. تسلم النسخة الثانية في أجل خمسة أيام من أيام العمل، وتظل بطاقة الطالب إلزامية لولوج قاعة "
          "الامتحان."),
    Block("retrait_diplome",
          "سحب الدبلوم : الإجازة والماستر وشهادة النجاح",
          "يسحب الدبلوم من مصلحة الدبلومات بالكلية بعد المداولات النهائية وتوقيع لجنة المناقشة. يدلي الخريج ببطاقة "
          "التعريف الوطنية الأصلية ونسخة من وصل طلب الدبلوم. وفي انتظار الدبلوم تسلم شهادة النجاح عند الطلب "
          "بمصلحة الشؤون الطلابية. ويشترط لسحب الدبلوم من طرف الغير وكالة مصادق عليها، ويمكن للخريج الاستفسار "
          "عن جاهزية الدبلوم لدى المصلحة المعنية."),
))

AR_2 = Doc("05_AR_Examens_Transfert_FPL.pdf", "AR", (
    Block("validation_module",
          "نظام الامتحانات : استيفاء الوحدة",
          "تعتبر الوحدة مستوفاة إذا حصل الطالب على نقطة تساوي أو تفوق عشرة على عشرين. تحتسب نقطة الوحدة من معدل "
          "العناصر المكونة لها حسب معاملاتها. الوحدة المستوفاة تبقى مكتسبة نهائيا ولا يمكن إعادة اجتيازها. تعلن "
          "النتائج بالكلية وتنشر على الفضاء الرقمي للطالب بعد مداولات لجنة الامتحانات، ولا تعتبر النقطة نهائية "
          "إلا بعد مصادقة اللجنة على المحضر النهائي."),
    Block("compensation",
          "التكامل بين الوحدات واستيفاء الفصل",
          "يستوفى الفصل بالتكامل إذا كان المعدل العام للوحدات يساوي أو يفوق عشرة على عشرين شريطة ألا تقل أي نقطة "
          "عن خمسة على عشرين. وجود نقطة واحدة أقل من خمسة على عشرين يمنع التكامل ويجب على الطالب إعادة اجتياز "
          "الوحدة المعنية في الدورة الاستدراكية. الوحدات المستوفاة بالتكامل تكتسب مع ما يقابلها من رصيد، ولا يعاد اجتيازها في أي دورة لاحقة."),
    Block("rattrapage",
          "الدورة الاستدراكية : شروطها وموعدها",
          "تنظم الدورة الاستدراكية بعد الدورة العادية للوحدات غير المستوفاة. يعيد الطالب اجتياز الوحدات التي تقل "
          "نقطتها عن عشرة على عشرين فقط. تعوض النقطة المحصل عليها في الاستدراك نقطة الدورة العادية بالنسبة للوحدة "
          "المعنية. يعلن عن جدول الامتحانات بالكلية وعلى الفضاء الرقمي للطالب قبل سبعة أيام على الأقل من انطلاق "
          "الدورة، ولا يسمح بإعادة الوحدات المستوفاة لتحسين النقطة."),
    Block("absence_examen",
          "تبرير الغياب عن الامتحان : شهادة طبية داخل ثماني وأربعين ساعة",
          "يجب تبرير كل غياب عن الامتحان. يودع الطالب شهادة طبية لدى مصلحة الشؤون الطلابية داخل أجل ثماني وأربعين "
          "ساعة من تاريخ الامتحان. في حالة قبول التبرير يحتفظ الطالب بحقه في اجتياز الدورة الاستدراكية. وفي غياب "
          "الوثيقة المبررة داخل هذا الأجل تمنح النقطة صفر للامتحان الذي تم التغيب عنه، ويسلم للطالب وصل إيداع "
          "الشهادة الطبية."),
    Block("discipline_examen",
          "الانضباط داخل قاعة الامتحان : التأخر وبطاقة الطالب والغش",
          "يمنع الدخول إلى قاعة الامتحان بعد مرور خمس عشرة دقيقة على انطلاق الاختبار. يجب على الطالب الإدلاء "
          "ببطاقة الطالب أو ببطاقة التعريف الوطنية. يجب إغلاق الهواتف المحمولة ووضعها بعيدا. كل محاولة غش تؤدي "
          "إلى إلغاء الاختبار وإحالة الطالب على المجلس التأديبي للكلية، ويجب احترام مكان الجلوس المخصص واتباع "
          "تعليمات المراقبين."),
    Block("transfert",
          "الانتقال الجامعي وتغيير الشعبة بالكلية",
          "يقدم طلب الانتقال إلى مؤسسة جامعية أخرى أو تغيير الشعبة كتابيا إلى عميد الكلية قبل متم شتنبر. يتضمن "
          "الملف رسالة تحفيزية وكشف النقط وشهادة النجاح ونسخة من بطاقة التعريف الوطنية وموافقة المؤسسة المستقبلة. "
          "تدرس لجنة بيداغوجية كل طلب حسب المقاعد المتوفرة وتعلن القرار عن طريق التعليق، ويفضل إيداع الطلب "
          "في أقرب وقت."),
))

AR_3 = Doc("06_AR_Bourse_AMO_Stage_FPL.pdf", "AR", (
    Block("minhaty_eligibilite",
          "المنحة الجامعية منحتي : شروط الاستفادة",
          "يقدم طلب المنحة الجامعية عبر منصة منحتي باستعمال رقم مسار وبطاقة التعريف الوطنية والتسجيل في السجل "
          "الاجتماعي الموحد. إيداع الطلب لا يضمن الاستفادة، إذ يرتبط منح المنحة بالمعايير الاجتماعية التي تحددها "
          "الوزارة. يجب على الطالب الممنوح التسجيل بالكلية كل سنة للحفاظ على حقه، ويفضل الاحتفاظ بمرجع الطلب "
          "وبما يثبت إيداعه."),
    Block("minhaty_redoublement",
          "المنحة وتكرار السنة الجامعية : نصف منحة",
          "في حالة تكرار السنة الجامعية تخفض المنحة إلى النصف أي نصف منحة وتسترجع كاملة عند النجاح. يشترط على "
          "الطالب الممنوح التسجيل الإداري والبيداغوجي كل سنة. ويحتفظ الطالب الذي ينتقل إلى السلك الموالي بحقه في "
          "المنحة شريطة النجاح في السنة التي يتابعها. ولا يطبق هذا التخفيض إلا على السنة المكررة، وتعود المنحة "
          "إلى وضعها العادي بعد استيفاء السنة."),
    Block("minhaty_reclamation",
          "شكاية حول تأخر صرف المنحة : الملف المطلوب",
          "لتقديم شكاية حول تأخر صرف المنحة، يجب إيداع ملف بمكتب المنح بالكلية مرفوقا بنسخة من بطاقة التعريف "
          "الوطنية وشهادة التسجيل وكشف الهوية البنكية. يذكر في الشكاية رقم طلب المنحة. تحال الشكاية على المصالح "
          "المختصة بالمكتب الوطني للأعمال الجامعية الاجتماعية والثقافية، ويفضل الاحتفاظ بنسخة من الملف المودع "
          "ووصل الإيداع."),
    Block("amo",
          "التغطية الصحية للطلبة : التأمين الإجباري الأساسي عن المرض",
          "يستفيد طلبة التعليم العالي من التأمين الإجباري الأساسي عن المرض الخاص بالطلبة. يتم التسجيل عبر "
          "الإنترنت في بوابة الصندوق الوطني للضمان الاجتماعي ببطاقة التعريف الوطنية ورقم مسار، بعد التسجيل "
          "الإداري بالكلية. تسري التغطية طيلة مدة الدراسة، ولا يحتاج الطالب المغطى عبر أحد والديه إلى تسجيل ثان."),
    Block("stage_conditions",
          "اتفاقية التدريب ومشروع نهاية الدراسة : شروط الاستفادة",
          "تمنح اتفاقية التدريب أو مشروع نهاية الدراسة للطلبة المسجلين بصفة قانونية في السنة الثالثة من الإجازة، "
          "أي الفصل الخامس والفصل السادس، وفي سلك الماستر، والحاصلين على موافقة كتابية من مؤسسة مستقبلة. يجب أن "
          "يصادق منسق الشعبة على موضوع التدريب. ولا يمكن بدء أي تدريب دون اتفاقية موقعة من جميع الأطراف."),
    Block("stage_pieces",
          "اتفاقية التدريب : الوثائق المطلوبة وأجل الإيداع",
          "يجب إيداع ملف اتفاقية التدريب قبل عشرة أيام على الأقل من بداية التدريب. يتكون الملف من ثلاث نسخ من "
          "الاتفاقية موقعة من الطالب والمؤسسة المستقبلة، وشهادة التأمين عن المسؤولية المدنية، ثم توقيع منسق "
          "الشعبة وعميد الكلية. تسلم للطالب نسخة موقعة، وتحتفظ الكلية بنسخة ثانية والمؤسسة المستقبلة بنسخة ثالثة. لا يقبل أي ملف ناقص أو مودع خارج الأجل."),
    Block("horaires",
          "ساعات استقبال مصلحة الشؤون الطلابية بالكلية",
          "تفتح مصلحة الشؤون الطلابية أبوابها من الاثنين إلى الجمعة، من التاسعة إلى الثانية عشرة صباحا ومن الثانية "
          "والنصف إلى الرابعة والنصف بعد الزوال. وتغلق يومي السبت والأحد وأيام العطل. هذه الساعات إرشادية وقد "
          "تتغير خلال فترات التسجيل والامتحانات، وتعلق بمدخل مصلحة الشؤون الطلابية بالكلية. يرجى الحضور قبل نهاية الاستقبال بنصف ساعة على الأقل."),
    Block("contacts",
          "معلومات الاتصال بالكلية متعددة التخصصات بالعرائش",
          "الكلية متعددة التخصصات بالعرائش، جامعة عبد المالك السعدي، المغرب. العنوان البريدي صندوق بريد رقم "
          "سبعمائة وخمسة وأربعون، المكتب الرئيسي للبريد، العرائش. رقم الهاتف والموقع الإلكتروني الرسميان معلنان "
          "في الصفحة الرسمية للكلية. لأي طلب وثيقة، توجه إلى شباك مصلحة الشؤون الطلابية حاملا بطاقة الطالب أو "
          "بطاقة التعريف الوطنية."),
))

EN_1 = Doc("07_EN_Enrollment_Certificates_FPL.pdf", "EN", (
    Block("inscription_nouveaux",
          "Enrollment of new baccalaureate graduates at FPL Larache",
          "New high school graduates first complete an online pre-registration on the Abdelmalek Essaadi University "
          "portal, then submit their paper file to the registrar's office (scolarité) of the Polydisciplinary Faculty "
          "of Larache between September 1 and 15. The file contains: the original Baccalaureate and 2 legalized "
          "copies, 2 copies of the national ID card (CIN), 4 passport photos and the student insurance receipt."),
    Block("reinscription",
          "Re-enrollment of S3, S5 and Master students",
          "Continuing students (S3, S5 and Master) renew their registration online through the Student Digital "
          "Workspace (ENT) before September 30. Re-enrollment requires that the previous semester was validated or "
          "that repeating the year was authorized. After the online validation, the student prints the re-enrollment "
          "form and hands it to the registrar's office to receive an updated student card."),
    Block("attestation_scolarite",
          "School enrollment certificate (attestation de scolarité): delay and pick-up",
          "The enrollment certificate (attestation de scolarité) is requested through the Student Digital Workspace "
          "(ENT) of the faculty. It is ready within 24 to 48 working hours. The student collects it at the registrar's "
          "window by showing the student card or the national ID card (CIN). The student must be regularly enrolled "
          "for the current academic year."),
    Block("releve_notes",
          "Transcript of grades (relevé de notes): how to obtain it",
          "The transcript of grades (relevé de notes) is issued after the official publication of the results of the "
          "regular session or of the resit session. The student submits the request form together with a copy of the "
          "student card. The transcript is handed only to the student; a third person must present a legalized power "
          "of attorney and their own ID card. It is issued within 48 working hours."),
    Block("duplicata_carte",
          "Replacement of a lost or stolen student card",
          "If a student card is lost or stolen, the student submits a replacement request to the registrar's office "
          "with a loss declaration, a copy of the CIN and 2 passport photos. In case of theft, a copy of the police "
          "report is required. The replacement card is issued within 5 working days. The student card remains "
          "mandatory to enter the exam room."),
    Block("retrait_diplome",
          "Collecting the diploma: Bachelor's or Master's degree and certificate of success",
          "The diploma is collected at the diploma office of the faculty after the final deliberation and the "
          "signature of the jury. The graduate shows the original national ID card (CIN) and a copy of the diploma "
          "request receipt. While waiting for the diploma, a certificate of success is issued on request by the "
          "registrar's office. Collection by a third person requires a legalized power of attorney."),
))

EN_2 = Doc("08_EN_Exams_Internship_FPL.pdf", "EN", (
    Block("validation_module",
          "Exam regulations: how a module is validated",
          "A module is validated when the student obtains a grade greater than or equal to 10/20. The module grade is "
          "the average of its components weighted by their coefficients. A validated module is permanently acquired "
          "and cannot be taken again. Results are posted at the faculty and published on the ENT after the jury "
          "deliberation."),
    Block("compensation",
          "Compensation between modules and semester validation",
          "A semester is validated by compensation when the overall average of its modules is greater than or equal "
          "to 10/20 and no grade is below 05/20. A single grade below 05/20 blocks the compensation, and the module "
          "concerned must be retaken in the resit session. Modules validated by compensation are acquired together "
          "with their credits."),
    Block("rattrapage",
          "Resit session (rattrapage): eligible modules and schedule",
          "The resit session (rattrapage) is held after the regular session for modules that were not validated. "
          "Students retake only the modules with a grade below 10/20. The grade obtained in the resit replaces the "
          "grade of the regular session for that module. The exam timetable is posted at the faculty and on the ENT "
          "at least 7 days before the session starts."),
    Block("absence_examen",
          "Justifying an absence from an exam: medical certificate within 48 hours",
          "Every absence from an exam must be justified. The student submits a medical certificate to the registrar's "
          "office within 48 hours after the exam. If the absence is accepted, the student keeps the right to take "
          "the resit session. Without a justification submitted within that time, the grade zero is given to the "
          "missed exam."),
    Block("discipline_examen",
          "Exam room discipline: late arrival, student card and cheating",
          "Entry to the exam room is refused after 15 minutes of delay. Students must show their student card or "
          "national ID card. Mobile phones must be switched off and put away. Any attempt to cheat leads to the "
          "cancellation of the exam and a referral to the disciplinary board of the faculty. Students must follow the "
          "invigilators' instructions."),
    Block("stage_conditions",
          "Internship agreement (convention de stage) and PFE: eligibility",
          "The internship agreement (convention de stage) or final-year project (PFE) is open to students regularly "
          "enrolled in the 3rd year of the Bachelor (S5/S6) and in Master programs who hold the written approval of a "
          "host organization. The internship topic must be approved by the program coordinator. No internship may "
          "start without an agreement signed by all parties."),
    Block("stage_pieces",
          "Internship agreement: required documents and submission deadline",
          "The internship agreement file must be submitted at least 10 days before the internship starts. It contains "
          "3 copies of the agreement signed by the student and the host organization, the civil liability insurance "
          "certificate, and the signatures of the program coordinator and of the Dean of FPL. One signed copy is "
          "returned to the student."),
))

EN_3 = Doc("09_EN_Scholarship_AMO_Transfer_Contacts_FPL.pdf", "EN", (
    Block("minhaty_eligibilite",
          "University scholarship (Minhaty): eligibility",
          "The university scholarship is requested online on the Minhaty platform with the Massar number, the CIN and "
          "the registration in the Unified Social Registry (RSU). Submitting the application does not guarantee the "
          "award: it depends on the social criteria set by the ministry. A scholarship holder must enroll at FPL every "
          "year to keep the right to the scholarship."),
    Block("minhaty_redoublement",
          "Scholarship and repeating a year: half scholarship",
          "If a student repeats an academic year, the Minhaty scholarship is reduced by half (half scholarship) and "
          "is restored in full once the student validates the year. The scholarship holder must renew the "
          "administrative and pedagogical enrollment every year. A student who moves on to the next cycle keeps the "
          "right to the scholarship provided that the year is passed."),
    Block("minhaty_reclamation",
          "Scholarship complaint for a payment delay: required documents",
          "To file a complaint about a delay in the payment of the scholarship, the student submits a file to the "
          "scholarship office of the faculty with a copy of the national ID card (CIN), the enrollment certificate "
          "and a bank account statement (RIB). The scholarship application number must be quoted in the complaint, "
          "which is forwarded to ONOUSC, the national office in charge of student social services."),
    Block("amo",
          "Student health coverage: AMO compulsory health insurance",
          "Higher-education students are covered by the compulsory basic health insurance (AMO for students). "
          "Registration is done online on the CNSS portal with the CIN and the Massar number, after the "
          "administrative enrollment at FPL. The coverage is valid for the duration of the studies. A student who is "
          "already covered through a parent does not need to register again."),
    Block("transfert",
          "University transfer and change of study program",
          "A transfer to or from another university institution and a change of study program are requested in "
          "writing from the Dean before the end of September. The file contains a motivation letter, the transcript "
          "of grades, the certificate of success, a copy of the CIN and the agreement of the receiving institution. "
          "A pedagogical committee reviews each request according to available places and posts its decision."),
    Block("horaires",
          "Opening hours of the FPL registrar's office (scolarité)",
          "The registrar's office (scolarité) of FPL is open Monday to Friday, from 9:00 to 12:00 and from 14:30 to "
          "16:30. It is closed on Saturdays, Sundays and public holidays. These hours are indicative: they may change "
          "during enrollment and exam periods and are posted at the entrance of the registrar's office."),
    Block("contacts",
          "Official contact details of the Polydisciplinary Faculty of Larache",
          "Polydisciplinary Faculty of Larache (FPL), Abdelmalek Essaâdi University. Postal address: B.P 745, Poste "
          "Principale, Larache 92004, Morocco. Telephone: +212 5 39 52 39 60. Website: www.fpl.ma. For any "
          "document request, go to the registrar's window with your student card or your national ID card (CIN)."),
))

DOCS: tuple[Doc, ...] = (FR_1, FR_2, FR_3, AR_1, AR_2, AR_3, EN_1, EN_2, EN_3)
LATIN_OR_DIGIT = re.compile(r"[A-Za-z0-9()/\-]")


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def find_font() -> str:
    font = next((p for p in FONT_CANDIDATES if Path(p).exists()), None)
    if font is None:
        sys.exit("Aucune police TTF compatible arabe/latin trouvée.")
    return font


def simulate_chunks(text: str) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []
    current_len = 0
    for word in text.split():
        current.append(word)
        current_len += len(word) + 1
        if current_len >= CHUNK_CHARS:
            chunks.append(" ".join(current))
            current = current[-CHUNK_OVERLAP_WORDS:]
            current_len = sum(len(w) + 1 for w in current)
    if current and (not chunks or len(current) > CHUNK_OVERLAP_WORDS):
        chunks.append(" ".join(current))
    return chunks


def check_corpus() -> list[str]:
    errors: list[str] = []
    for doc in DOCS:
        for page, block in enumerate(doc.blocks, start=1):
            where = f"{doc.filename} p.{page} [{block.topic}]"
            n = len(block.text)
            if not MIN_BLOCK_CHARS <= n <= MAX_BLOCK_CHARS:
                errors.append(f"{where} : {n} caractères (attendu {MIN_BLOCK_CHARS}-{MAX_BLOCK_CHARS})")
            if len(simulate_chunks(normalize(block.text))) != 1:
                errors.append(f"{where} : donnerait plusieurs chunks")
            if doc.lang == "AR" and LATIN_OR_DIGIT.search(block.text):
                errors.append(f"{where} : le texte arabe ne doit contenir ni latin, ni chiffre, ni parenthèse")
    return errors


def wrap_words(pdf: FPDF, text: str, max_width: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and pdf.get_string_width(candidate) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def draw_rtl_line_visual(pdf: FPDF, line: str, right_x: float, y: float) -> None:
    fragments = BidiParagraph(line, base_direction=TextDirection.RTL).get_bidi_fragments()
    parts = [t[::-1] if d == TextDirection.RTL else t for t, d in fragments]
    x = right_x - sum(pdf.get_string_width(p) for p in parts)
    for part in parts:
        pdf.text(x, y, part)
        x += pdf.get_string_width(part)


def render_pdf(doc: Doc, out_path: Path, font_path: str, mode: str) -> None:
    margin = 22.0
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(False)
    pdf.set_margins(margin, 25, margin)
    pdf.add_font("Body", "", font_path)
    if mode == "shaped":
        pdf.set_text_shaping(True)
    width = pdf.w - 2 * margin
    for block in doc.blocks:
        pdf.add_page()
        if mode == "visual":
            y = 32.0
            for text, size, leading in ((block.title, 15, 9), (block.body, 12, 8)):
                pdf.set_font("Body", size=size)
                for line in wrap_words(pdf, text, width):
                    draw_rtl_line_visual(pdf, line, pdf.w - margin, y)
                    y += leading
                y += 4
            end_y = y
        else:
            align = "L" if mode == "ltr" else "R"
            pdf.set_font("Body", size=15)
            pdf.multi_cell(0, 9, block.title, align=align, new_x="LMARGIN", new_y="NEXT")
            pdf.ln(5)
            pdf.set_font("Body", size=12)
            pdf.multi_cell(0, 8, block.body, align=align, new_x="LMARGIN", new_y="NEXT")
            end_y = pdf.get_y()
        if end_y > pdf.h - 20:
            raise RuntimeError(f"{doc.filename} : bloc '{block.topic}' dépasse la page")
    pdf.output(str(out_path))


def verify_pdf(doc: Doc, path: Path) -> tuple[bool, bool]:
    reader = PdfReader(str(path))
    plain_ok = layout_ok = len(reader.pages) == len(doc.blocks)
    for page, block in zip(reader.pages, doc.blocks):
        expected = normalize(block.text)
        plain_ok &= normalize(page.extract_text() or "") == expected
        layout_ok &= normalize(page.extract_text(extraction_mode="layout") or "") == expected
    return plain_ok, layout_ok


def build_doc(doc: Doc, out_path: Path, font_path: str) -> tuple[str, str]:
    modes = (("visual", "logical") if HAS_BIDI else ("logical",)) if doc.lang == "AR" else ("ltr",)
    layout_only: str | None = None
    for mode in modes:
        render_pdf(doc, out_path, font_path, mode)
        plain_ok, layout_ok = verify_pdf(doc, out_path)
        if plain_ok:
            return mode, "plain"
        if layout_ok and layout_only is None:
            layout_only = mode
    if layout_only is not None:
        render_pdf(doc, out_path, font_path, layout_only)
        return layout_only, "layout"
    raise RuntimeError(f"{doc.filename} : pypdf ne restitue pas le texte source (plain et layout).")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--visual", action="store_true",
                        help="écrit aussi des copies lisibles (arabe relié) dans docs_visual/ (non indexées)")
    args = parser.parse_args()

    errors = check_corpus()
    if errors:
        print("Corpus invalide :")
        print("\n".join("  - " + e for e in errors))
        return 1

    font_path = find_font()
    print(f"Police utilisée : {font_path}")

    DATA_DIR.mkdir(exist_ok=True)
    removed = [p for p in DATA_DIR.glob("*.pdf")]
    for old in removed:
        old.unlink()
    print(f"{len(removed)} ancien(s) PDF supprimé(s) de data/")

    manifest: dict = {"chunk_chars": CHUNK_CHARS, "topics": {}, "pages": {}}
    lengths: list[int] = []
    needs_layout = False

    print(f"\n{'Fichier':<46} {'Pages':>5} {'Car. min-max':>13} {'Écriture':>9} {'Extraction':>11}")
    print("-" * 90)
    for doc in DOCS:
        try:
            mode, extraction = build_doc(doc, DATA_DIR / doc.filename, font_path)
        except RuntimeError as exc:
            print(f"ERREUR : {exc}")
            return 1
        needs_layout |= extraction == "layout"
        sizes = [len(b.text) for b in doc.blocks]
        lengths += sizes
        print(f"{doc.filename:<46} {len(doc.blocks):>5} {min(sizes):>6}-{max(sizes):<6} {mode:>9} {extraction:>11}")
        for page, block in enumerate(doc.blocks, start=1):
            manifest["topics"].setdefault(block.topic, []).append(
                {"file": doc.filename, "page": page, "lang": doc.lang})
            manifest["pages"][f"{doc.filename}#{page}"] = normalize(block.text)

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    if args.visual:
        try:
            import uharfbuzz  # noqa: F401
        except ImportError:
            print("\n--visual ignoré : installez uharfbuzz (pip install uharfbuzz) pour relier les lettres arabes.")
        else:
            VISUAL_DIR.mkdir(exist_ok=True)
            for doc in DOCS:
                render_pdf(doc, VISUAL_DIR / doc.filename, font_path, "shaped" if doc.lang == "AR" else "ltr")
            print(f"\nCopies lisibles (rendu arabe correct, NON indexables) : {VISUAL_DIR}")

    print("-" * 90)
    print(f"{len(DOCS)} PDF, {len(lengths)} pages (1 chunk attendu par page), "
          f"{min(lengths)}-{max(lengths)} caractères par bloc (< {CHUNK_CHARS}).")
    print(f"Manifeste pour evaluate_rag.py : {MANIFEST_PATH.name}")
    if needs_layout:
        print(
            "\nATTENTION : avec votre version de pypdf, l'arabe n'est exact qu'en mode 'layout'. Dans rag_engine.py,\n"
            "build_index(), remplacez  page.extract_text()  par  page.extract_text(extraction_mode=\"layout\")."
        )
    print("\nÉtapes suivantes : python evaluate_rag.py   puis, dans l'interface, « Réindexer les PDF ».")
    return 0


if __name__ == "__main__":
    sys.exit(main())