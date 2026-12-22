from datetime import datetime, timezone

from sqlmodel import Session, select

from app.auth import hash_password
from app.database import engine
from app.models import Category, Rule, User

USERS = [
    {"username": "hongson", "password": "son123", "display_name": "Hồng Sơn", "email": "hongson@boundary.app"},
    {"username": "haanh", "password": "haanh123", "display_name": "Hà Anh", "email": "haanh@boundary.app"},
]

CATEGORIES = [
    {"name": "Giao tiếp & Giải quyết mâu thuẫn", "icon": "", "sort_order": 1},
    {"name": "Thời gian riêng & Không gian cá nhân", "icon": "", "sort_order": 2},
    {"name": "Mạng xã hội & Người khác giới", "icon": "", "sort_order": 3},
    {"name": "Tài chính & Chi tiêu", "icon": "", "sort_order": 4},
    {"name": "Gia đình & Bạn bè", "icon": "", "sort_order": 5},
]

RULES = {
    "Giao tiếp & Giải quyết mâu thuẫn": [
        {
            "title": "Không được im lặng chiến tranh lạnh quá 1 ngày",
            "description": "Dù giận đến đâu, cả hai phải nói chuyện lại trong vòng 24 giờ. Có thể xin thời gian bình tĩnh nhưng phải nói rõ: 'Anh/Em cần thời gian suy nghĩ, nhưng mình sẽ nói chuyện lại vào [thời điểm cụ thể]'.",
            "created_by": "hongson",
        },
        {
            "title": "Không nói lời xúc phạm nhân phẩm khi cãi nhau",
            "description": "Tuyệt đối không được dùng những từ ngữ hạ thấp nhân phẩm, chửi bới, hay đem gia đình đối phương ra nói. Tranh luận vấn đề, không tấn công con người.",
            "created_by": "haanh",
        },
        {
            "title": "Chủ động xin lỗi khi sai, không đổ lỗi",
            "description": "Người sai phải chủ động nhận lỗi trước, không viện cớ hay đổ lỗi ngược. Người kia cũng cần chấp nhận lời xin lỗi chân thành, không nhắc lại chuyện cũ để trách móc.",
            "created_by": "hongson",
        },
        {
            "title": "Không đem chuyện riêng tư của hai người kể cho người ngoài",
            "description": "Mọi mâu thuẫn, cãi vã, chuyện tế nhị giữa hai người phải được giữ kín. Không kể cho bạn bè, đồng nghiệp hay đăng lên mạng xã hội dù là gián tiếp.",
            "created_by": "haanh",
        },
        {
            "title": "Nói thẳng thay vì để bụng rồi bùng nổ",
            "description": "Nếu không hài lòng điều gì, hãy nói ra ngay lúc đó một cách nhẹ nhàng thay vì tích tụ rồi bùng phát. Dùng câu 'Anh/Em cảm thấy...' thay vì 'Anh/Em luôn luôn...'.",
            "created_by": "hongson",
        },
    ],
    "Thời gian riêng & Không gian cá nhân": [
        {
            "title": "Tôn trọng thời gian riêng của nhau",
            "description": "Mỗi người được quyền có thời gian cho sở thích cá nhân (đọc sách, chơi game, đi gym...) mà không bị trách móc. Nhưng phải đảm bảo không ảnh hưởng đến thời gian chung đã hẹn.",
            "created_by": "haanh",
        },
        {
            "title": "Không kiểm tra điện thoại của nhau lén lút",
            "description": "Tin tưởng là nền tảng. Không lén xem tin nhắn, lịch sử cuộc gọi hay mạng xã hội của đối phương. Nếu nghi ngờ, hãy nói chuyện trực tiếp thay vì hành động lén lút.",
            "created_by": "hongson",
        },
        {
            "title": "Mỗi tuần phải có ít nhất 1 buổi hẹn chất lượng",
            "description": "Dù bận đến đâu, ít nhất mỗi tuần phải dành 1 buổi (tối thiểu 2-3 tiếng) để ở bên nhau, không điện thoại, không công việc. Có thể đi ăn, dạo phố, nấu ăn cùng nhau, hoặc chỉ đơn giản ngồi nói chuyện.",
            "created_by": "haanh",
        },
        {
            "title": "Báo trước khi có kế hoạch riêng",
            "description": "Nếu có kế hoạch đi chơi với bạn bè hay làm gì riêng, hãy thông báo cho đối phương trước ít nhất nửa ngày. Không phải xin phép, mà là tôn trọng và chia sẻ.",
            "created_by": "hongson",
        },
    ],
    "Mạng xã hội & Người khác giới": [
        {
            "title": "Không nhắn tin riêng thân mật với người khác giới",
            "description": "Có thể nói chuyện bình thường trong nhóm hoặc về công việc. Nhưng không nhắn tin riêng mang tính tâm sự, tán tỉnh, hoặc gửi hình ảnh cá nhân cho người khác giới.",
            "created_by": "haanh",
        },
        {
            "title": "Không giấu giếm các mối quan hệ",
            "description": "Nếu có bạn khác giới mới quen hoặc người cũ liên lạc lại, phải nói cho đối phương biết. Sự minh bạch tạo nên sự tin tưởng.",
            "created_by": "hongson",
        },
        {
            "title": "Không like/thả tim ảnh khêu gợi của người khác",
            "description": "Tôn trọng đối phương bằng cách không tương tác (like, comment thả thính) với ảnh gợi cảm hoặc bài đăng khêu gợi của người khác giới trên mạng xã hội.",
            "created_by": "haanh",
        },
        {
            "title": "Công khai mối quan hệ ở mức cả hai thoải mái",
            "description": "Thống nhất mức độ công khai trên mạng xã hội. Không nhất thiết phải đăng ảnh đôi liên tục, nhưng cũng không được giấu giếm như thể mình đang single.",
            "created_by": "hongson",
        },
    ],
    "Tài chính & Chi tiêu": [
        {
            "title": "Minh bạch tài chính lớn",
            "description": "Các khoản chi tiêu lớn (trên 2 triệu đồng) phải thông báo và bàn bạc với nhau trước. Không phải xin phép mà là tôn trọng và cùng lên kế hoạch tài chính.",
            "created_by": "hongson",
        },
        {
            "title": "Chia sẻ chi phí chung hợp lý",
            "description": "Khi đi chơi, ăn uống, hoặc chi tiêu chung, cả hai cùng chia sẻ theo khả năng. Không để một người luôn phải trả hết. Có thể luân phiên hoặc chia theo tỷ lệ thu nhập.",
            "created_by": "haanh",
        },
        {
            "title": "Mỗi người có quỹ cá nhân riêng",
            "description": "Ngoài chi tiêu chung, mỗi người được quyền có khoản tiền riêng để chi tiêu tự do mà không cần giải trình. Đây là quyền tự do cá nhân trong mối quan hệ.",
            "created_by": "hongson",
        },
        {
            "title": "Không vay mượn lớn mà không bàn bạc",
            "description": "Nếu cần vay tiền hoặc cho ai mượn tiền số lượng lớn, phải nói chuyện với đối phương trước. Vì nó ảnh hưởng đến kế hoạch tài chính chung của cả hai.",
            "created_by": "haanh",
        },
    ],
    "Gia đình & Bạn bè": [
        {
            "title": "Tôn trọng gia đình đối phương",
            "description": "Luôn giữ thái độ lịch sự, tôn trọng với gia đình người yêu. Không nói xấu, chê bai gia đình đối phương dù trong bất kỳ hoàn cảnh nào, kể cả khi đang giận.",
            "created_by": "haanh",
        },
        {
            "title": "Không để bạn bè can thiệp quá sâu vào mối quan hệ",
            "description": "Bạn bè có thể cho lời khuyên, nhưng quyết định cuối cùng thuộc về hai người. Không để bạn bè xúi giục, gây chia rẽ hoặc chi phối cách mình đối xử với người yêu.",
            "created_by": "hongson",
        },
        {
            "title": "Ưu tiên nhau trong các dịp quan trọng",
            "description": "Sinh nhật, lễ Tết, các sự kiện quan trọng của gia đình đối phương - cả hai nên cố gắng sắp xếp tham dự. Nếu không thể, phải thông báo trước và thể hiện sự quan tâm.",
            "created_by": "haanh",
        },
        {
            "title": "Giữ ranh giới rõ ràng với người yêu cũ",
            "description": "Không liên lạc, gặp gỡ riêng với người yêu cũ trừ khi thực sự cần thiết (ví dụ: cùng công ty). Nếu tình cờ gặp hoặc bị liên lạc, phải thông báo cho đối phương ngay.",
            "created_by": "hongson",
        },
    ],
}


def seed_data():
    with Session(engine) as session:
        existing = session.exec(select(User)).first()
        if existing:
            return

        for u in USERS:
            user = User(
                username=u["username"],
                email=u["email"],
                hashed_password=hash_password(u["password"]),
                display_name=u["display_name"],
            )
            session.add(user)

        cat_map = {}
        for c in CATEGORIES:
            cat = Category(**c)
            session.add(cat)
            session.flush()
            cat_map[cat.name] = cat.id

        now = datetime.now(timezone.utc)
        for cat_name, rules in RULES.items():
            for r in rules:
                rule = Rule(
                    category_id=cat_map[cat_name],
                    title=r["title"],
                    description=r["description"],
                    created_by=r["created_by"],
                    created_at=now,
                )
                session.add(rule)

        session.commit()
