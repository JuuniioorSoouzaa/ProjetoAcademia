import os
import re
import unittest
from concurrent.futures import Future
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4


if not os.getenv('HIGH_DB_NAME', '').startswith('high_academia_test_'):
    raise RuntimeError('Use um banco de teste com nome começando por high_academia_test_.')

from server import app, reset_token_hash, transaction
from werkzeug.security import generate_password_hash


def run_email_task(function, *args):
    result = Future()
    result.set_result(function(*args))
    return result


class PasswordResetTests(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()
        self.email = f'reset-{uuid4().hex[:12]}@example.invalid'
        self.password = 'senha-antiga-1234'
        self.new_password = 'nova-senha-1234'
        self.mail = []
        mailer = patch('server.send_email', side_effect=lambda *message: self.mail.append(message))
        worker = patch('server.password_reset_pool.submit', side_effect=run_email_task)
        for adapter in (mailer, worker):
            adapter.start()
            self.addCleanup(adapter.stop)

    def create_account(self, role):
        with transaction() as cursor:
            student_id = None
            if role == 'aluno':
                cursor.execute('''
                    INSERT INTO students (full_name, email, phone) VALUES ('Aluno teste', %s, '48999999999') RETURNING id
                ''', (self.email,))
                student_id = cursor.fetchone()[0]
            cursor.execute('''
                INSERT INTO web_accounts (email, display_name, password_hash, role, student_id, unit_id)
                VALUES (%s, 'Conta de teste', %s, %s, %s, %s) RETURNING id
            ''', (self.email, generate_password_hash(self.password), role, student_id,
                  'florianopolis' if role == 'equipe' else None))
            return cursor.fetchone()[0]

    def request_reset(self, role='aluno', email=None):
        return self.client.post('/api/senha/solicitar', json={'email': email or self.email, 'role': role})

    def recovery_link(self):
        message = self.mail[-1][2]
        self.assertNotIn(self.password, message)
        return urlsplit(re.search(r'https?://\S+', message).group())

    def redeem(self, token, confirmation=None):
        return self.client.post('/api/senha/redefinir', json={
            'token': token, 'password': self.new_password,
            'passwordConfirmation': confirmation if confirmation is not None else self.new_password,
        })

    def test_response_is_generic_and_resend_waits_one_minute(self):
        self.create_account('aluno')
        responses = [self.request_reset(email='unknown@example.invalid'), self.request_reset('equipe'),
                     self.request_reset(), self.request_reset()]
        self.assertTrue(all(response.status_code == 202 for response in responses))
        self.assertTrue(all(response.json == responses[0].json for response in responses))
        self.assertEqual(len(self.mail), 1)
        self.assertEqual(self.mail[0][0], self.email)

    def test_password_reset_invalidates_old_sessions_and_link(self):
        account_id = self.create_account('equipe')
        old_client = app.test_client()
        login = {'email': self.email, 'role': 'equipe', 'password': self.password}
        self.assertEqual(old_client.post('/api/sessao', json=login).status_code, 200)
        self.assertEqual(old_client.get('/api/painel').status_code, 200)
        self.assertEqual(self.request_reset('equipe').status_code, 202)
        link = self.recovery_link()
        token = parse_qs(link.fragment)['token'][0]
        self.assertEqual(parse_qs(link.query), {'perfil': ['equipe']})
        with transaction() as cursor:
            cursor.execute('SELECT token_hash FROM password_resets WHERE account_id = %s', (account_id,))
            self.assertEqual(cursor.fetchone()[0], reset_token_hash(token))

        self.assertEqual(self.redeem(token, confirmation='incompatível').status_code, 400)
        self.assertEqual(self.redeem(token).json, {'role': 'equipe'})
        self.assertEqual(self.redeem(token).status_code, 422)
        self.assertEqual(old_client.get('/api/painel').status_code, 401)
        self.assertEqual(old_client.post('/api/sessao', json=login).status_code, 401)
        self.assertEqual(old_client.post('/api/sessao', json={**login, 'password': self.new_password}).status_code, 200)

    def test_expired_links_fail_and_a_new_link_can_be_requested(self):
        account_id = self.create_account('aluno')
        self.assertEqual(self.request_reset().status_code, 202)
        first_token = parse_qs(self.recovery_link().fragment)['token'][0]
        with transaction() as cursor:
            cursor.execute('''
                UPDATE password_resets SET requested_at = now() - interval '31 minutes',
                    expires_at = now() - interval '1 minute' WHERE account_id = %s
            ''', (account_id,))
        self.assertEqual(self.redeem(first_token).status_code, 422)
        self.assertEqual(self.request_reset().status_code, 202)
        second_token = parse_qs(self.recovery_link().fragment)['token'][0]
        self.assertNotEqual(first_token, second_token)
        self.assertEqual(self.redeem(second_token).status_code, 200)


if __name__ == '__main__':
    unittest.main()
