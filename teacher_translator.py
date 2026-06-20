import sqlite3
import datetime


class LaoSiMiDaSystem:
    def __init__(self, db_name='laosimida.db'):
        self.DBName = db_name
        self.setup_DB()

    def setup_DB(self):
        """初始化資料庫，建立四個核心資料表"""
        self.create_sentences_table()
        self.create_user_ideas_table()
        self.create_users_table()
        self.create_sentence_teachers_table()
        self.init_default_data()  # 強制檢查並智慧補齊經典名句

    def get_connection(self):
        return sqlite3.connect(self.DBName)

    def create_sentences_table(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sentences (
                sentence_id INTEGER PRIMARY KEY AUTOINCREMENT,
                teacher_sentence TEXT NOT NULL,
                translation TEXT NOT NULL,
                agree_votes INTEGER DEFAULT 0,
                disagree_votes INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()

    def create_user_ideas_table(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_ideas (
                idea_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                teacher_sentence TEXT NOT NULL,
                translation TEXT NOT NULL,
                is_official INTEGER DEFAULT 0,
                status TEXT DEFAULT 'pending',
                submit_time DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()

    def create_users_table(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                translate_count INTEGER DEFAULT 0,
                adopted_ideas INTEGER DEFAULT 0
            )
        """)
        conn.commit()
        conn.close()

    def create_sentence_teachers_table(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sentence_teachers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sentence_id INTEGER NOT NULL,
                teacher_name TEXT NOT NULL,
                votes INTEGER DEFAULT 0,
                FOREIGN KEY(sentence_id) REFERENCES sentences(sentence_id)
            )
        """)
        conn.commit()
        conn.close()

    def init_default_data(self):
        """智慧逐條檢查！確保絕對有詞可查"""
        default_data = [
            ('這道題我講過很多次了', '你們怎麼還是不會'),
            ('體育老師今天有事', '這節課改上數學'),
            ('整棟樓就你們班最吵', '其實每個班都被這麼說過'),
            ('再講兩分鐘就下課', '準備拖堂10分鐘'),
            ('看我幹嘛？看黑板！', '我臉上有答案嗎？'),
            ('看黑板幹嘛？看書！', '書上都有寫'),
            ('沒人舉手是吧？那我點名了', '死亡點名開始')
        ]
        conn = self.get_connection()
        cursor = conn.cursor()

        for teacher, trans in default_data:
            cursor.execute("SELECT 1 FROM sentences WHERE teacher_sentence = ?", (teacher,))
            if not cursor.fetchone():
                cursor.execute("INSERT INTO sentences (teacher_sentence, translation) VALUES (?, ?)", (teacher, trans))

        conn.commit()
        conn.close()

    # --- 功能一：翻譯 ---
    def search_sentences(self, input_text, mode='teacher_to_subtext'):
        conn = self.get_connection()
        cursor = conn.cursor()
        sentence_data = None

        sql_query = """
            SELECT sentence_id, teacher_sentence, translation, agree_votes, disagree_votes 
            FROM sentences 
            WHERE {column} LIKE ?
        """

        if mode == 'teacher_to_subtext':
            cursor.execute(sql_query.format(column='teacher_sentence'), (f'%{input_text}%',))
        else:
            cursor.execute(sql_query.format(column='translation'), (f'%{input_text}%',))

        sentence_data = cursor.fetchall()
        conn.close()
        return sentence_data

    def record_translation_event(self, user_id):
        if user_id == 'guest':
            return
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        cursor.execute("UPDATE users SET translate_count = translate_count + 1 WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()

    # --- 功能二：使用者新增 Idea 與 管理員審核 ---
    def add_idea(self, user_id, teacher_sentence, translation):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_ideas (user_id, teacher_sentence, translation) 
            VALUES (?, ?, ?)
        """, (user_id, teacher_sentence, translation))
        cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (user_id,))
        conn.commit()
        conn.close()
        return "提交成功！等待「歐陽建泓隊」審核。"

    def review_idea(self, admin_team, idea_id, action):
        if admin_team != "歐陽建泓隊":
            return "權限不足：只有「歐陽建泓隊」可以修改資料庫！"

        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM user_ideas WHERE idea_id = ?", (idea_id,))
        idea = cursor.fetchone()

        if not idea:
            conn.close()
            return "找不到該 ID 的創意。"

        user_id = idea[1]
        t_sentence = idea[2]
        trans = idea[3]

        if action == 'approve':
            cursor.execute("UPDATE user_ideas SET status='approved', is_official=1 WHERE idea_id=?", (idea_id,))
            cursor.execute("INSERT INTO sentences (teacher_sentence, translation) VALUES (?, ?)", (t_sentence, trans))
            cursor.execute("UPDATE users SET adopted_ideas = adopted_ideas + 1 WHERE user_id=?", (user_id,))
            msg = f"已採納 ID {idea_id}，並更新至資料庫。"
        else:
            cursor.execute("UPDATE user_ideas SET status='rejected' WHERE idea_id=?", (idea_id,))
            msg = f"已駁回 ID {idea_id}。"

        conn.commit()
        conn.close()
        return msg

    def get_pending_ideas(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM user_ideas WHERE status = 'pending'")
        results = cursor.fetchall()
        conn.close()
        return results

    # --- 功能三：成就徽章 ---
    def check_badges(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT translate_count, adopted_ideas FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()

        if not result:
            return ["尚未有任何記錄"]

        t_count, a_count = result
        badges = []

        if t_count >= 10:
            badges.append("初露鋒芒 (翻譯滿10句)")
        if t_count >= 30:
            badges.append("熟能生巧 (翻譯滿30句)")
        if t_count >= 100:
            badges.append("潛台詞大師 (翻譯滿100句)")
        if a_count >= 5:
            badges.append("靈感迸發 (被採納5條創意)")

        if not badges:
            badges.append("目前無徽章，繼續加油！")
        return badges

    # --- 功能四：互動投票與優化列表 ---
    def vote(self, sentence_id, is_agree):
        conn = self.get_connection()
        cursor = conn.cursor()
        if is_agree:
            cursor.execute("UPDATE sentences SET agree_votes = agree_votes + 1 WHERE sentence_id = ?", (sentence_id,))
        else:
            cursor.execute("UPDATE sentences SET disagree_votes = disagree_votes + 1 WHERE sentence_id = ?",
                           (sentence_id,))
        conn.commit()
        conn.close()
        return "投票成功！感謝您的反饋。"

    def get_low_agreement_sentences(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT sentence_id, teacher_sentence, translation, agree_votes, disagree_votes 
            FROM sentences 
            WHERE (agree_votes + disagree_votes) > 5 
            AND (CAST(agree_votes AS FLOAT) / (agree_votes + disagree_votes)) < 0.5
        """)
        results = cursor.fetchall()
        conn.close()
        return results

    # --- ✨ 新增：智慧隨機推薦單條語錄功能 ✨ ---
    def get_random_recommendation(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            SELECT teacher_sentence, translation 
            FROM sentences 
            ORDER BY RANDOM() 
            LIMIT 1
        """)
        result = cursor.fetchone()
        conn.close()
        return result

    # --- 輔助與老師關聯區 ---
    def get_user_translation_count(self, user_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT translate_count FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else 0

    def get_total_translation_count(self):
        conn = self.get_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT SUM(translate_count) FROM users")
            result = cursor.fetchone()
        except:
            result = [0]
        conn.close()
        return result[0] if result and result[0] is not None else 0

    def add_teacher_association(self, sentence_id, teacher_name):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM sentence_teachers WHERE sentence_id = ? AND teacher_name = ?",
                       (sentence_id, teacher_name))
        if cursor.fetchone():
            conn.close()
            return "這位老師已經在名單中了！"
        cursor.execute("INSERT INTO sentence_teachers (sentence_id, teacher_name) VALUES (?, ?)",
                       (sentence_id, teacher_name))
        conn.commit()
        conn.close()
        return "新增成功！"

    def get_associated_teachers(self, sentence_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, teacher_name, votes FROM sentence_teachers WHERE sentence_id = ? ORDER BY votes DESC",
            (sentence_id,))
        rows = cursor.fetchall()
        conn.close()
        return rows

    def vote_associated_teacher(self, association_id):
        conn = self.get_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE sentence_teachers SET votes = votes + 1 WHERE id = ?", (association_id,))
        conn.commit()
        conn.close()
        return "投票成功！"

    # --- 🔮 金句生成器對接核心 (保留) 🔮 ---
    def get_master_gold_sentence(self):
        try:
            import os
            if not os.path.exists('sentences.db'):
                return "❌ 找不到金句庫！請確認 sentences.db 檔案已經在 LaoSiMiDa 資料夾內。"

            conn = sqlite3.connect('sentences.db')
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            if not tables:
                conn.close()
                return "🔮 金句資料庫內目前沒有建立任何資料表喔！"

            target_table = tables[0][0]
            cursor.execute(f"SELECT * FROM {target_table} ORDER BY RANDOM() LIMIT 1;")
            row = cursor.fetchone()
            conn.close()

            if row:
                str_fields = [str(item).strip() for item in row if item]
                if str_fields:
                    best_quote = max(str_fields, key=len)
                    return best_quote
                return str(row[0])
            else:
                return "🔮 金句資料庫裡面空空如也～"
        except Exception as e:
            return f"❌ 讀取金句失敗！\n錯誤原因：{e}"