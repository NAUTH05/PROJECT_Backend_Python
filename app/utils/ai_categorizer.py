import re
from typing import Tuple

RULES = {
    "Food & Drinks": [
        r"milk tea", r"trà sữa", r"coffee", r"cà phê", r"beer", r"bia",
        r"restaurant", r"nhà hàng", r"food", r"ăn", r"drink", r"uống",
        r"pizza", r"burger", r"noodle", r"phở", r"bún", r"cơm", r"snack",
        r"bánh", r"kem", r"juice", r"nước ngọt", r"coca", r"pepsi",
    ],
    "Transportation": [
        r"grab", r"taxi", r"uber", r"bus", r"xe buýt", r"gasoline", r"xăng",
        r"parking", r"đỗ xe", r"petrol", r"fuel", r"xe ôm", r"gojek",
        r"vé tàu", r"vé máy bay", r"train", r"flight", r"airline",
    ],
    "Education": [
        r"book", r"sách", r"course", r"khóa học", r"tuition", r"học phí",
        r"school", r"trường", r"university", r"đại học", r"python",
        r"tutorial", r"class", r"lớp học", r"notebook", r"stationery",
    ],
    "Entertainment": [
        r"cinema", r"rạp chiếu", r"movie", r"phim", r"game", r"trò chơi",
        r"concert", r"nhạc", r"spotify", r"netflix", r"youtube premium",
        r"ticket", r"vé", r"event", r"sự kiện", r"karaoke",
    ],
    "Healthcare": [
        r"hospital", r"bệnh viện", r"pharmacy", r"nhà thuốc", r"medicine",
        r"thuốc", r"doctor", r"bác sĩ", r"dental", r"nha khoa",
        r"clinic", r"phòng khám", r"vitamin", r"supplement",
    ],
    "Shopping": [
        r"shopee", r"lazada", r"tiki", r"amazon", r"clothes", r"quần áo",
        r"shoes", r"giày", r"bag", r"túi", r"watch", r"đồng hồ",
        r"fashion", r"thời trang", r"shirt", r"áo", r"pants", r"quần",
    ],
    "Housing": [
        r"rent", r"thuê nhà", r"landlord", r"chủ nhà", r"apartment",
        r"căn hộ", r"room", r"phòng", r"maintenance", r"sửa chữa",
        r"furniture", r"nội thất", r"electricity", r"điện",
    ],
    "Utilities": [
        r"water", r"nước", r"electric", r"điện", r"internet", r"wifi",
        r"phone bill", r"hóa đơn điện thoại", r"gas", r"cable",
        r"subscription", r"viettel", r"mobifone", r"vinaphone",
    ],
    "Travel": [
        r"hotel", r"khách sạn", r"resort", r"travel", r"du lịch",
        r"tour", r"airbnb", r"hostel", r"vacation", r"kỳ nghỉ",
        r"passport", r"visa", r"luggage", r"hành lý",
    ],
    "Personal Care": [
        r"haircut", r"cắt tóc", r"salon", r"spa", r"beauty", r"làm đẹp",
        r"cosmetic", r"mỹ phẩm", r"gym", r"fitness", r"nail", r"makeup",
        r"shampoo", r"dầu gội", r"toothpaste", r"kem đánh răng",
    ],
    "Salary": [r"salary", r"lương", r"wage", r"paycheck", r"monthly salary"],
    "Freelance": [r"freelance", r"contract work", r"project fee", r"consulting"],
    "Business": [r"revenue", r"business income", r"profit", r"doanh thu"],
    "Investment": [r"dividend", r"stock", r"cổ phiếu", r"investment", r"đầu tư", r"interest", r"lãi suất"],
    "Gift": [r"gift", r"quà tặng", r"birthday", r"sinh nhật", r"bonus", r"thưởng"],
}

try:
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.naive_bayes import MultinomialNB
    import numpy as np

    _train_texts = []
    _train_labels = []
    for cat, patterns in RULES.items():
        for p in patterns:
            _train_texts.append(p.replace(r"\\", ""))
            _train_labels.append(cat)

    _vectorizer = TfidfVectorizer()
    _X = _vectorizer.fit_transform(_train_texts)
    _clf = MultinomialNB()
    _clf.fit(_X, _train_labels)
    _ML_AVAILABLE = True
except Exception:
    _ML_AVAILABLE = False


def categorize_description(description: str) -> Tuple[str, float]:
    desc_lower = description.lower()

    for category, patterns in RULES.items():
        for pattern in patterns:
            if re.search(pattern, desc_lower):
                return category, 0.95

    if _ML_AVAILABLE:
        try:
            vec = _vectorizer.transform([desc_lower])
            proba = _clf.predict_proba(vec)[0]
            best_idx = proba.argmax()
            return _clf.classes_[best_idx], float(proba[best_idx])
        except Exception:
            pass

    return "Other", 0.5
