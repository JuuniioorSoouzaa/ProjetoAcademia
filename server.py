import hashlib
import hmac
import os
import re
import secrets
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
from ipaddress import IPv4Address
from pathlib import Path
from threading import BoundedSemaphore

import click
import pg8000.dbapi as pg
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, request, session
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash, generate_password_hash

from email_delivery import send_email


ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
trusted_hosts = ['127.0.0.1', 'localhost']
if lan_ip := os.getenv('HIGH_DEV_LAN_IP'):
    address = IPv4Address(lan_ip)
    if not address.is_private or address.is_loopback or address.is_link_local:
        raise ValueError('HIGH_DEV_LAN_IP deve ser um endereço IPv4 privado da rede local.')
    trusted_hosts.append(str(address))
app = Flask(__name__, static_folder=ROOT / 'dist', static_url_path='')
app.config.update(
    SECRET_KEY=os.environ['HIGH_SESSION_SECRET'],
    TRUSTED_HOSTS=trusted_hosts,
    SESSION_COOKIE_NAME='high_session',
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    MAX_CONTENT_LENGTH=16 * 1024,
)
TEST_PAYMENTS = os.getenv('HIGH_ENABLE_TEST_PAYMENTS') == '1'
DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(32))
MAIL_ERRORS = (OSError, ValueError, KeyError)
password_reset_pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='password-mail')
password_reset_slots = BoundedSemaphore(16)


@contextmanager
def transaction():
    connection = pg.connect(
        host='127.0.0.1', port=int(os.getenv('HIGH_DB_PORT', '5433')),
        database=os.getenv('HIGH_DB_NAME', 'high_academia'), user='high_academia',
        password=os.environ['HIGH_DB_PASSWORD'], timeout=5,
    )
    try:
        yield connection.cursor()
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


@app.before_request
def require_same_origin_json():
    if request.path.startswith('/api/') and request.method == 'POST':
        origin = request.headers.get('Origin')
        if origin and origin != request.host_url.rstrip('/'):
            abort(403, 'Origem da solicitação inválida.')
        if request.mimetype != 'application/json':
            abort(415, 'Envie os dados como JSON.')


@app.after_request
def avoid_caching_account_data(response):
    if request.path.startswith('/api/') or request.path == '/recuperar-senha.html':
        response.headers['Cache-Control'] = 'no-store'
    if request.path == '/recuperar-senha.html':
        response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@app.errorhandler(HTTPException)
def api_error(error):
    if request.path.startswith('/api/'):
        return jsonify(error=error.description), error.code
    return error


@app.errorhandler(pg.Error)
def database_error(error):
    app.logger.error('Falha na operação PostgreSQL (%s)', type(error).__name__)
    return jsonify(error='O banco de dados está indisponível no momento.'), 503


def incoming_data():
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400, 'Formato de dados inválido.')
    return data


def field(data, key, maximum, *, required=True, strip=True):
    value = data.get(key, '')
    if isinstance(value, str):
        value = value.strip() if strip else value
        if len(value) <= maximum and '\x00' not in value and (value or not required):
            return value
    abort(400, 'Confira os campos preenchidos.')


def valid_email(value):
    return len(value) <= 120 and re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z0-9]{2,63}", value)


def confirmed_address(data):
    email = field(data, 'email', 120).lower()
    confirmation = field(data, 'emailConfirmation', 120).lower()
    if not valid_email(email) or confirmation != email:
        abort(400, 'Digite um e-mail válido e confirme o mesmo endereço.')
    return email


def normalized_cpf(value):
    if not re.fullmatch(r'(?:[0-9]{11}|[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2})', value):
        abort(400, 'Informe um CPF válido.')
    digits = value.replace('.', '').replace('-', '')
    if len(set(digits)) == 1:
        abort(400, 'Informe um CPF válido.')
    for length in (9, 10):
        total = sum(int(digit) * weight for digit, weight in zip(digits[:length], range(length + 1, 1, -1)))
        if int(digits[length]) != (total * 10 % 11) % 10:
            abort(400, 'Informe um CPF válido.')
    return digits


def verification_hash(challenge_id, code):
    return hmac.digest(app.secret_key.encode(), f'email-otp:{challenge_id}:{code}'.encode(), 'sha256').hex()


@app.post('/api/verificacao-email')
def send_verification():
    email = confirmed_address(incoming_data())
    code = f'{secrets.randbelow(1_000_000):06d}'
    challenge_id = secrets.token_urlsafe(24)
    try:
        with transaction() as cursor:
            cursor.execute('SELECT 1 FROM web_accounts WHERE email = %s', (email,))
            if cursor.fetchone():
                abort(409, 'Este e-mail já está cadastrado. Entre na sua conta para continuar.')
            cursor.execute("DELETE FROM email_verifications WHERE expires_at < now() - interval '1 hour'")
            cursor.execute('''
                INSERT INTO email_verifications (email, challenge_id, code_hash, sent_at, expires_at)
                VALUES (%s, %s, %s, now(), now() + interval '10 minutes')
                ON CONFLICT (email) DO UPDATE SET
                    challenge_id = excluded.challenge_id, code_hash = excluded.code_hash,
                    sent_at = excluded.sent_at, expires_at = excluded.expires_at,
                    attempts = 0, verified_at = NULL
                WHERE email_verifications.sent_at <= now() - interval '60 seconds'
                RETURNING email
            ''', (email, challenge_id, verification_hash(challenge_id, code)))
            if not cursor.fetchone():
                abort(429, 'Aguarde 1 minuto antes de pedir outro código.')
            send_email(email, 'Seu código de confirmação | HIGH Academia',
                       f'Seu código de confirmação é {code}.\n\n'
                       'Ele é válido por 10 minutos. Digite o código no cadastro da HIGH Academia.\n'
                       'Se você não pediu este código, ignore este e-mail.')
    except MAIL_ERRORS as error:
        app.logger.warning('Falha no envio do código (%s)', type(error).__name__)
        abort(503, 'Não foi possível enviar o código. Tente novamente em instantes.')
    session['email_challenge'] = challenge_id
    return jsonify(sent=True)


@app.post('/api/verificacao-email/confirmar')
def confirm_verification():
    data = incoming_data()
    email = confirmed_address(data)
    code = field(data, 'code', 6)
    if not re.fullmatch(r'[0-9]{6}', code):
        abort(400, 'Informe os 6 dígitos do código.')
    challenge_id = session.get('email_challenge')
    if not challenge_id:
        abort(422, 'Solicite um código nesta página para confirmar o e-mail.')
    with transaction() as cursor:
        cursor.execute('''
            SELECT code_hash, attempts FROM email_verifications
            WHERE email = %s AND challenge_id = %s AND expires_at > now() FOR UPDATE
        ''', (email, challenge_id))
        row = cursor.fetchone()
        if not row or row[1] >= 5:
            abort(422, 'O código expirou ou atingiu o limite de tentativas. Solicite outro.')
        if not hmac.compare_digest(row[0], verification_hash(challenge_id, code)):
            cursor.execute('UPDATE email_verifications SET attempts = attempts + 1 WHERE email = %s', (email,))
            message = ('Limite de tentativas atingido. Solicite outro código.' if row[1] == 4
                       else 'Código incorreto. Confira o e-mail e tente novamente.')
            return jsonify(error=message), 422
        cursor.execute('''
            UPDATE email_verifications SET verified_at = coalesce(verified_at, now()) WHERE email = %s
        ''', (email,))
    return jsonify(verified=True)


def deliver_welcome(account_id):
    try:
        with transaction() as cursor:
            cursor.execute('''
                SELECT a.email, w.message FROM welcome_emails w JOIN web_accounts a ON a.id = w.account_id
                WHERE w.account_id = %s AND w.sent_at IS NULL FOR UPDATE OF w
            ''', (account_id,))
            row = cursor.fetchone()
            if row:
                send_email(row[0], 'Boas-vindas à HIGH Academia', row[1])
                cursor.execute('UPDATE welcome_emails SET sent_at = now() WHERE account_id = %s', (account_id,))
    except (*MAIL_ERRORS, pg.Error) as error:
        app.logger.warning('E-mail de boas-vindas pendente (%s)', type(error).__name__)
        return False
    return True


def queue_welcome(cursor, account, order):
    base_url = (os.getenv('HIGH_PUBLIC_URL') or request.host_url).rstrip('/')
    reais, centavos = divmod(order['price'] - order['discount'], 100)
    amount = f'R$ {reais:,}'.replace(',', '.') + f',{centavos:02d}'
    message = (f"Olá, {account['name']}!\n\nSeu cadastro na HIGH Academia foi concluído.\n\n"
               f"Plano: {order['name']}\nUnidade: {order['unitName']}\n"
               f"Duração: {order['days']} dias de acesso após a ativação\n"
               f"Valor da matrícula: {amount}\nPagamento: pendente (ambiente de teste)\n\n"
               f"Acesse a Área do aluno em {base_url}/login.html e entre com o e-mail e a senha "
               "que você cadastrou. Lá você pode acompanhar sua matrícula.\n\nEquipe HIGH Academia")
    cursor.execute('INSERT INTO welcome_emails (account_id, message) VALUES (%s, %s)', (account['id'], message))


def current_account(cursor, role=None):
    cursor.execute('''
        SELECT id, email, display_name, role, student_id, unit_id
        FROM web_accounts WHERE id = %s AND session_version = %s AND is_active
    ''', (session.get('account_id'), session.get('account_version', 0)))
    row = cursor.fetchone()
    if not row:
        return None
    account = dict(zip(('id', 'email', 'name', 'role', 'studentId', 'unitId'), row))
    if role and account['role'] != role:
        abort(403, 'Este acesso é reservado a alunos.')
    return account


def start_session(account_id, version=0):
    session.clear()
    session.permanent = True
    session['account_id'] = account_id
    session['account_version'] = version


@app.get('/')
def home():
    return app.send_static_file('index.html')


@app.get('/api/catalogo')
def catalog():
    with transaction() as cursor:
        cursor.execute('SELECT id, name, duration_days, price_cents FROM plans WHERE is_active ORDER BY price_cents, id')
        plans = [dict(id=row[0], name=row[1], days=row[2], price=row[3]) for row in cursor.fetchall()]
        cursor.execute('SELECT id, name FROM units ORDER BY name')
        units = [dict(id=row[0], name=row[1]) for row in cursor.fetchall()]
        cursor.execute('''
            SELECT c.code, c.discount_percent, array_agg(cp.plan_id ORDER BY cp.plan_id), c.first_enrollment_only
            FROM coupons c JOIN coupon_plans cp ON cp.coupon_code = c.code
            JOIN plans p ON p.id = cp.plan_id AND p.is_active
            WHERE c.is_active AND (c.starts_at IS NULL OR c.starts_at <= now())
                AND (c.ends_at IS NULL OR c.ends_at > now())
            GROUP BY c.code ORDER BY c.code LIMIT 1
        ''')
        row = cursor.fetchone()
    coupon = dict(code=row[0], percent=row[1], eligiblePlanIds=row[2], featuredPlanId=row[2][0],
                  firstEnrollmentOnly=row[3]) if row else None
    return jsonify(plans=plans, units=units, coupon=coupon, testPayments=TEST_PAYMENTS)


@app.get('/api/sessao')
def get_session():
    with transaction() as cursor:
        account = current_account(cursor)
        if not account:
            return jsonify(account=None, hasEnrollment=False)
        cursor.execute('''
            SELECT EXISTS(SELECT 1 FROM enrollments WHERE student_id = %s AND starts_at IS NOT NULL)
        ''', (account['studentId'],))
        return jsonify(account=account, hasEnrollment=cursor.fetchone()[0])


@app.post('/api/sessao')
def login():
    data = incoming_data()
    email = field(data, 'email', 120).lower()
    password = field(data, 'password', 128, strip=False)
    role = field(data, 'role', 12)
    with transaction() as cursor:
        cursor.execute('''
            SELECT id, password_hash, session_version FROM web_accounts WHERE email = %s AND role = %s AND is_active
        ''', (email, role))
        row = cursor.fetchone()
    if not check_password_hash(row[1] if row else DUMMY_HASH, password) or not row:
        abort(401, 'E-mail ou senha inválidos para este tipo de acesso.')
    start_session(row[0], row[2])
    if role == 'aluno':
        deliver_welcome(row[0])
    return jsonify(role=role)


@app.post('/api/sair')
def logout():
    session.clear()
    return '', 204


def reset_token_hash(token):
    return hashlib.sha256(token.encode('ascii')).hexdigest()


def issue_password_reset(email, role, base_url):
    token = secrets.token_urlsafe(32)
    try:
        with transaction() as cursor:
            cursor.execute('''
                SELECT id FROM web_accounts WHERE email = %s AND role = %s AND is_active FOR UPDATE
            ''', (email, role))
            account = cursor.fetchone()
            if not account:
                return
            cursor.execute('''
                INSERT INTO password_resets (account_id, token_hash, requested_at, expires_at)
                VALUES (%s, %s, now(), now() + interval '30 minutes')
                ON CONFLICT (account_id) DO UPDATE SET token_hash = excluded.token_hash,
                    requested_at = excluded.requested_at, expires_at = excluded.expires_at
                WHERE password_resets.requested_at <= now() - interval '60 seconds'
                RETURNING account_id
            ''', (account[0], reset_token_hash(token)))
            if not cursor.fetchone():
                return
        query = '?perfil=equipe' if role == 'equipe' else ''
        link = f'{base_url}/recuperar-senha.html{query}#token={token}'
        send_email(email, 'Redefinição de senha | HIGH Academia',
                   f'Para criar uma nova senha, acesse este link:\n{link}\n\n'
                   'O link vale por 30 minutos e pode ser usado uma vez.\n'
                   'Se você não solicitou a alteração, ignore este e-mail.')
    except (*MAIL_ERRORS, pg.Error) as error:
        app.logger.warning('Falha no envio da recuperação de senha (%s)', type(error).__name__)


@app.post('/api/senha/solicitar')
def request_password_reset():
    data = incoming_data()
    email = field(data, 'email', 120).lower()
    role = field(data, 'role', 12)
    if not valid_email(email) or role not in ('aluno', 'equipe'):
        abort(400, 'Informe um e-mail válido e escolha a área de acesso.')
    base_url = (os.getenv('HIGH_PUBLIC_URL') or request.host_url).rstrip('/')
    if password_reset_slots.acquire(blocking=False):
        try:
            task = password_reset_pool.submit(issue_password_reset, email, role, base_url)
        except RuntimeError:
            password_reset_slots.release()
            raise
        task.add_done_callback(lambda _task: password_reset_slots.release())
    return jsonify(accepted=True), 202


@app.post('/api/senha/redefinir')
def reset_password():
    data = incoming_data()
    token = field(data, 'token', 43)
    password = field(data, 'password', 128, strip=False)
    confirmation = field(data, 'passwordConfirmation', 128, strip=False)
    if len(password) < 8 or password != confirmation:
        abort(400, 'Use pelo menos 8 caracteres e confirme a mesma senha.')
    invalid_link = 'O link expirou ou já foi usado. Solicite outro para redefinir sua senha.'
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        abort(422, invalid_link)
    digest = reset_token_hash(token)
    with transaction() as cursor:
        cursor.execute('''
            SELECT a.id, a.role FROM web_accounts a JOIN password_resets r ON r.account_id = a.id
            WHERE r.token_hash = %s AND r.expires_at > now() AND a.is_active FOR UPDATE OF a
        ''', (digest,))
        account = cursor.fetchone()
        if not account:
            abort(422, invalid_link)
        cursor.execute('''
            DELETE FROM password_resets WHERE account_id = %s AND token_hash = %s AND expires_at > now()
            RETURNING account_id
        ''', (account[0], digest))
        if not cursor.fetchone():
            abort(422, invalid_link)
        cursor.execute('''
            UPDATE web_accounts SET password_hash = %s, session_version = session_version + 1 WHERE id = %s
        ''', (generate_password_hash(password), account[0]))
    session.clear()
    return jsonify(role=account[1])


def coupon_for_plan(cursor, code, plan_id, student_id):
    if not code:
        return 0
    cursor.execute('''
        SELECT c.discount_percent, c.first_enrollment_only
        FROM coupons c JOIN coupon_plans cp ON cp.coupon_code = c.code
        WHERE c.code = %s AND cp.plan_id = %s AND c.is_active
            AND (c.starts_at IS NULL OR c.starts_at <= now())
            AND (c.ends_at IS NULL OR c.ends_at > now())
    ''', (code, plan_id))
    row = cursor.fetchone()
    if not row:
        abort(422, 'Cupom inválido para o plano ou promoção encerrada.')
    if row[1]:
        cursor.execute('SELECT 1 FROM enrollments WHERE student_id = %s AND starts_at IS NOT NULL LIMIT 1', (student_id,))
        if cursor.fetchone():
            abort(422, 'Este cupom é exclusivo para a primeira matrícula.')
    return row[0]


def demo_order(cursor, *, student_id, enrollment_id=None):
    cursor.execute('''
        SELECT e.id, e.plan_id, p.name, e.duration_days, e.price_cents, e.discount_cents,
            e.unit_id, u.name, a.method, a.status, a.provider_reference,
            (e.ends_at AT TIME ZONE 'America/Sao_Paulo')::date::text, e.coupon_code
        FROM enrollments e JOIN plans p ON p.id = e.plan_id
        LEFT JOIN units u ON u.id = e.unit_id
        JOIN payments a ON a.enrollment_id = e.id AND a.provider = 'demo'
        WHERE e.student_id = %s AND (e.id = %s::bigint OR (%s::bigint IS NULL AND a.status = 'pending'))
        ORDER BY a.id DESC LIMIT 1
    ''', (student_id, enrollment_id, enrollment_id))
    row = cursor.fetchone()
    if not row:
        return None
    order = dict(zip(('enrollmentId', 'id', 'name', 'days', 'price', 'discount', 'unitId', 'unitName',
                      'method', 'status', 'number', 'ends', 'couponCode'), row))
    order['method'] = 'pix' if order['method'] == 'pix' else 'cartao'
    return order


@app.get('/api/matriculas/pendente')
def pending_enrollment():
    with transaction() as cursor:
        account = current_account(cursor, 'aluno')
        return jsonify(order=demo_order(cursor, student_id=account['studentId']) if account else None)


@app.get('/api/matriculas/<int:enrollment_id>')
def get_enrollment(enrollment_id):
    with transaction() as cursor:
        account = current_account(cursor, 'aluno')
        if not account:
            abort(401, 'Entre na área do aluno para consultar a matrícula.')
        order = demo_order(cursor, student_id=account['studentId'], enrollment_id=enrollment_id)
        if not order:
            abort(404, 'Matrícula não encontrada.')
        return jsonify(order=order)


@app.post('/api/matriculas')
def enroll():
    if not TEST_PAYMENTS:
        abort(503, 'O pagamento de teste está desativado.')
    data = incoming_data()
    plan_id = field(data, 'planId', 64)
    unit_id = field(data, 'unitId', 64)
    code = field(data, 'coupon', 32, required=False).upper()
    method = field(data, 'method', 8)
    if method not in ('pix', 'cartao'):
        abort(400, 'Escolha uma forma de pagamento.')

    new_account = False
    with transaction() as cursor:
        account = current_account(cursor, 'aluno')
        if not account:
            name = field(data, 'name', 100)
            email = confirmed_address(data)
            cpf = normalized_cpf(field(data, 'cpf', 14))
            phone = re.sub(r'[\s().-]', '', field(data, 'phone', 24))
            password = field(data, 'password', 128, strip=False)
            if not re.fullmatch(r'[0-9]{10,11}', phone) or len(password) < 8:
                abort(400, 'Informe celular com DDD e senha com pelo menos 8 caracteres.')
            cursor.execute('''
                DELETE FROM email_verifications WHERE email = %s AND challenge_id = %s
                    AND verified_at IS NOT NULL AND expires_at > now() RETURNING verified_at
            ''', (email, session.get('email_challenge')))
            verification = cursor.fetchone()
            if not verification:
                abort(422, 'Confirme seu e-mail com o código enviado antes de concluir o cadastro.')
            cursor.execute('SELECT 1 FROM web_accounts WHERE email = %s', (email,))
            if cursor.fetchone():
                abort(409, 'Este cadastro já existe. Entre na área do aluno para continuar.')
            cursor.execute('''
                INSERT INTO students (full_name, email, phone, cpf) VALUES (%s, %s, %s, %s)
                ON CONFLICT DO NOTHING RETURNING id
            ''', (name, email, phone, cpf))
            student = cursor.fetchone()
            if not student:
                abort(409, 'Já existe um cadastro com este e-mail ou CPF. Entre na área do aluno ou fale com a recepção.')
            cursor.execute('''
                INSERT INTO web_accounts (email, display_name, password_hash, role, student_id, email_verified_at)
                VALUES (%s, %s, %s, 'aluno', %s, %s) ON CONFLICT (email) DO NOTHING RETURNING id
            ''', (email, name, generate_password_hash(password), student[0], verification[0]))
            created = cursor.fetchone()
            if not created:
                abort(409, 'Este cadastro já existe. Entre na área do aluno para continuar.')
            account = dict(id=created[0], email=email, name=name, role='aluno', studentId=student[0], unitId=None)
            new_account = True

        student_id = account['studentId']
        cursor.execute('SELECT id FROM students WHERE id = %s FOR UPDATE', (student_id,))
        pending = demo_order(cursor, student_id=student_id)
        if pending:
            return jsonify(order=pending, account=account)

        cursor.execute('SELECT duration_days, price_cents FROM plans WHERE id = %s AND is_active', (plan_id,))
        plan = cursor.fetchone()
        cursor.execute('SELECT id FROM units WHERE id = %s', (unit_id,))
        if not plan or not cursor.fetchone():
            abort(422, 'Escolha um plano disponível e uma unidade válida.')
        duration, price = plan
        discount = (price * coupon_for_plan(cursor, code, plan_id, student_id) + 50) // 100
        if price == discount:
            abort(422, 'A demonstração aceita apenas matrículas com valor a pagar.')
        cursor.execute('''
            INSERT INTO enrollments (student_id, plan_id, unit_id, coupon_code, duration_days, price_cents, discount_cents)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id, total_cents
        ''', (student_id, plan_id, unit_id, code or None, duration, price, discount))
        enrollment_id, total = cursor.fetchone()
        cursor.execute('''
            INSERT INTO payments (enrollment_id, amount_cents, method, provider) VALUES (%s, %s, %s, 'demo')
        ''', (enrollment_id, total, 'pix' if method == 'pix' else 'card'))
        order = demo_order(cursor, student_id=student_id, enrollment_id=enrollment_id)
        if new_account:
            queue_welcome(cursor, account, order)
    if new_account:
        start_session(account['id'])
    welcome_sent = deliver_welcome(account['id']) if new_account else None
    return jsonify(order=order, account=account, welcomeEmailSent=welcome_sent), 201


@app.post('/api/matriculas/<int:enrollment_id>/pagamento-teste')
def finish_payment(enrollment_id):
    if not TEST_PAYMENTS:
        abort(503, 'O pagamento de teste está desativado.')
    result = field(incoming_data(), 'status', 8)
    if result not in ('approved', 'declined'):
        abort(400, 'Resultado de pagamento inválido.')
    with transaction() as cursor:
        account = current_account(cursor, 'aluno')
        if not account:
            abort(401, 'Entre na área do aluno para continuar.')
        student_id = account['studentId']
        cursor.execute('SELECT id FROM students WHERE id = %s FOR UPDATE', (student_id,))
        order = demo_order(cursor, student_id=student_id, enrollment_id=enrollment_id)
        if not order:
            abort(404, 'Matrícula não encontrada.')
        if order['status'] == 'pending':
            if result == 'approved':
                cursor.execute('''
                    UPDATE payments SET status = 'approved', approved_at = now(), provider_reference = %s
                    WHERE enrollment_id = %s AND provider = 'demo' AND status = 'pending'
                ''', (f'HIGH-{secrets.token_hex(8).upper()}', enrollment_id))
                cursor.execute('''
                    UPDATE enrollments SET status = 'active', starts_at = now(),
                        ends_at = now() + make_interval(days => duration_days) WHERE id = %s
                ''', (enrollment_id,))
            else:
                cursor.execute('''
                    UPDATE payments SET status = 'declined' WHERE enrollment_id = %s AND provider = 'demo' AND status = 'pending'
                ''', (enrollment_id,))
                cursor.execute("UPDATE enrollments SET status = 'cancelled' WHERE id = %s", (enrollment_id,))
        return jsonify(order=demo_order(cursor, student_id=student_id, enrollment_id=enrollment_id))


@app.get('/api/painel')
def dashboard():
    with transaction() as cursor:
        account = current_account(cursor)
        if not account:
            abort(401, 'Entre na sua conta para ver o painel.')
        cursor.execute('SELECT name FROM units WHERE id = %s', (account['unitId'],))
        unit = cursor.fetchone()
        student_id = account['studentId']
        unit_id = account['unitId']
        cursor.execute('''
            SELECT e.id, s.full_name, p.name, u.name,
                CASE WHEN e.status = 'active' AND e.ends_at <= now() THEN 'expired' ELSE e.status END,
                e.total_cents, (e.ends_at AT TIME ZONE 'America/Sao_Paulo')::date::text,
                EXISTS (SELECT 1 FROM payments a WHERE a.enrollment_id = e.id AND a.provider = 'demo')
            FROM enrollments e JOIN students s ON s.id = e.student_id JOIN plans p ON p.id = e.plan_id
            LEFT JOIN units u ON u.id = e.unit_id
            WHERE e.student_id = %s OR e.unit_id = %s
            ORDER BY e.id DESC LIMIT 100
        ''', (student_id, unit_id))
        columns = ('id', 'student', 'plan', 'unit', 'status', 'total', 'ends', 'demo')
        records = [dict(zip(columns, row)) for row in cursor.fetchall()]
    return jsonify(role=account['role'], name=account['name'], unit=unit[0] if unit else None, enrollments=records)


@app.cli.command('reenviar-boas-vindas')
def retry_welcome():
    """Tenta entregar e-mails de boas-vindas que ficaram pendentes."""
    with transaction() as cursor:
        cursor.execute('SELECT account_id FROM welcome_emails WHERE sent_at IS NULL ORDER BY created_at')
        accounts = [row[0] for row in cursor.fetchall()]
    sent = sum(deliver_welcome(account_id) for account_id in accounts)
    click.echo(f'{sent} enviado(s), {len(accounts) - sent} ainda pendente(s).')


@app.cli.command('criar-funcionario')
@click.argument('unit_id')
@click.option('--email', prompt='E-mail')
@click.option('--nome', prompt='Nome')
@click.password_option('--senha', prompt='Senha')
def create_staff(unit_id, email, nome, senha):
    """Cria uma conta de equipe vinculada à unidade indicada."""
    email, nome = email.strip().lower(), nome.strip()
    if not valid_email(email) or not 1 <= len(nome) <= 100 or not 8 <= len(senha) <= 128:
        raise click.ClickException('Informe nome, e-mail válido e senha com 8 a 128 caracteres.')
    with transaction() as cursor:
        cursor.execute('SELECT name FROM units WHERE id = %s', (unit_id,))
        unit = cursor.fetchone()
        if not unit:
            raise click.ClickException('Unidade inválida. Use florianopolis ou sao-jose.')
        cursor.execute('''
            INSERT INTO web_accounts (email, display_name, password_hash, role, unit_id)
            VALUES (%s, %s, %s, 'equipe', %s) ON CONFLICT (email) DO NOTHING RETURNING id
        ''', (email, nome, generate_password_hash(senha), unit_id))
        if not cursor.fetchone():
            raise click.ClickException('Já existe uma conta com esse e-mail.')
    click.echo(f'Conta da equipe criada para {unit[0]}.')
