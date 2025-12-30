from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3

app = Flask(__name__)
app.secret_key = "supersecretkey"  # 用于显示消息

DATABASE = 'library.db'


def init_db():
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()

        # 创建 users 表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                role INTEGER NOT NULL DEFAULT 0  -- 0: 普通用户, 1: 管理员
            )
        ''')

        # 插入测试用户（如果表为空）
        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            users = [
                ("admin", 1),
                ("张三", 0),
                ("李四", 0)
            ]
            cursor.executemany("INSERT INTO users (name, role) VALUES (?, ?)", users)
            conn.commit()

        # 创建 books 表（新增 borrower_id 字段）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS books (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                stock INTEGER NOT NULL DEFAULT 1,
                is_borrowed BOOLEAN NOT NULL DEFAULT 0,
                borrower_id INTEGER DEFAULT NULL  -- 记录借书人 ID
            )
        ''')

        # 插入测试图书（如果为空）
        cursor.execute("SELECT COUNT(*) FROM books")
        if cursor.fetchone()[0] == 0:
            books = [
                ("Python编程入门", "王强", 2, 0, None),
                ("算法导论", "Thomas H. Cormen", 1, 0, None),
                ("Web开发实战", "李明", 3, 0, None)
            ]
            cursor.executemany(
                "INSERT INTO books (title, author, stock, is_borrowed, borrower_id) VALUES (?, ?, ?, ?, ?)",
                books
            )
            conn.commit()


@app.before_request
def setup():
    init_db()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/books")
def list_books():
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        # 查询图书，并左连接用户表以获取借阅人姓名
        cursor.execute('''
            SELECT b.id, b.title, b.author, b.stock, b.is_borrowed, b.borrower_id, u.name 
            FROM books b 
            LEFT JOIN users u ON b.borrower_id = u.id
        ''')
        books = cursor.fetchall()
    return render_template("books.html", books=books)


@app.route("/add_book", methods=["GET", "POST"])
def add_book():
    if request.method == "POST":
        title = request.form["title"]
        author = request.form["author"]
        stock = int(request.form.get("stock", 1))
        with sqlite3.connect(DATABASE) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO books (title, author, stock) VALUES (?, ?, ?)",
                (title, author, stock)
            )
            conn.commit()
        flash(f"《{title}》已成功添加！")
        return redirect(url_for("list_books"))
    return '''
    <h2>添加新书</h2>
    <form method="post">
        标题: <input type="text" name="title" required><br><br>
        作者: <input type="text" name="author" required><br><br>
        库存: <input type="number" name="stock" value="1" min="1"><br><br>
        <button type="submit">添加</button>
    </form>
    <a href="/books">返回图书列表</a>
    '''


@app.route("/borrow/<int:book_id>", methods=["GET", "POST"])
def borrow_book(book_id):
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()

        # 获取图书信息
        cursor.execute("SELECT title, is_borrowed FROM books WHERE id = ?", (book_id,))
        book = cursor.fetchone()
        if not book:
            flash("图书不存在！")
            return redirect(url_for("list_books"))

        if book[1] == 1:  # 已被借出
            flash(f"《{book[0]}》已被借出，无法再次借阅！")
            return redirect(url_for("list_books"))

        if request.method == "POST":
            user_id = request.form["user_id"]
            # 检查用户是否存在
            cursor.execute("SELECT name FROM users WHERE id = ?", (user_id,))
            user = cursor.fetchone()
            if not user:
                flash("用户不存在！")
                return redirect(url_for("borrow_book", book_id=book_id))

            # 更新图书状态
            cursor.execute(
                "UPDATE books SET is_borrowed = 1, stock = stock - 1, borrower_id = ? WHERE id = ?",
                (user_id, book_id)
            )
            conn.commit()
            flash(f"《{book[0]}》已成功借给 {user[0]}！")
            return redirect(url_for("list_books"))

        # GET 请求：显示借书表单
        cursor.execute("SELECT id, name FROM users")
        all_users = cursor.fetchall()

        return render_template("borrow.html", book=book, users=all_users, book_id=book_id)


@app.route("/return/<int:book_id>")
def return_book(book_id):
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT title FROM books WHERE id = ?", (book_id,))
        book = cursor.fetchone()
        if not book:
            flash("图书不存在！")
        else:
            # 清除 borrower_id
            cursor.execute(
                "UPDATE books SET is_borrowed = 0, stock = stock + 1, borrower_id = NULL WHERE id = ?",
                (book_id,)
            )
            conn.commit()
            flash(f"《{book[0]}》已归还！")
    return redirect(url_for("list_books"))


@app.route("/users")
def list_users():
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, role FROM users")
        users = cursor.fetchall()
    return render_template("users.html", users=users)


@app.route("/add_user", methods=["POST"])
def add_user():
    name = request.form["name"]
    role = int(request.form["role"])
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO users (name, role) VALUES (?, ?)", (name, role))
        conn.commit()
    flash(f"用户 {name} 已添加！")
    return redirect(url_for("list_users"))


@app.route("/delete_user/<int:user_id>")
def delete_user(user_id):
    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.cursor()
        # 不允许删除正在借书的用户？可以加判断（简化版不处理）
        cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
    flash("用户已删除。")
    return redirect(url_for("list_users"))


if __name__ == "__main__":
    app.run(debug=True)
