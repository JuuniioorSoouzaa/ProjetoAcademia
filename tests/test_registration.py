import os
import re
import unittest
from unittest.mock import patch


if not os.getenv('HIGH_DB_NAME', '').startswith('high_academia_test_'):
    raise RuntimeError('Use um banco de teste com nome começando por high_academia_test_.')

from server import app, transaction


class RegistrationTests(unittest.TestCase):
    def setUp(self):
        app.config['TESTING'] = True
        self.client = app.test_client()
        self.data = {
            'name': 'Aluno de teste', 'phone': '48999999999',
            'password': 'senha-ficticia-123', 'cpf': '529.982.247-25',
            'planId': 'mensal', 'unitId': 'florianopolis', 'method': 'pix', 'coupon': 'HIGH10',
        }
        self.outbox = []
        mailer = patch('server.send_email', side_effect=lambda *message: self.outbox.append(message))
        mailer.start()
        self.addCleanup(mailer.stop)

    def address(self, prefix):
        email = f'{prefix}@example.invalid'
        return {'email': email, 'emailConfirmation': email}

    def send_code(self, address):
        response = self.client.post('/api/verificacao-email', json=address)
        self.assertEqual(response.status_code, 200, response.json)
        return re.search(r'\b[0-9]{6}\b', self.outbox[-1][2]).group()

    def confirm_code(self, address):
        code = self.send_code(address)
        response = self.client.post('/api/verificacao-email/confirmar', json={**address, 'code': code})
        self.assertEqual(response.status_code, 200, response.json)

    def test_mismatched_email_and_unverified_registration_are_rejected(self):
        address = self.address('unverified')
        result = self.client.post('/api/verificacao-email', json={**address, 'emailConfirmation': 'different@example.invalid'})
        self.assertEqual(result.status_code, 400)
        self.assertEqual(self.client.post('/api/matriculas', json={**self.data, **address}).status_code, 422)
        self.assertEqual(self.outbox, [])

    def test_code_is_limited_to_the_requesting_session_and_resend_is_limited(self):
        address = self.address('session')
        code = self.send_code(address)
        other_client = app.test_client()
        response = other_client.post('/api/verificacao-email/confirmar', json={**address, 'code': code})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(other_client.post('/api/verificacao-email', json=address).status_code, 429)
        self.assertEqual(len(self.outbox), 1)

    def test_five_wrong_attempts_block_a_correct_code(self):
        address = self.address('attempts')
        code = self.send_code(address)
        wrong_code = '000000' if code != '000000' else '000001'
        for _ in range(5):
            response = self.client.post('/api/verificacao-email/confirmar', json={**address, 'code': wrong_code})
            self.assertEqual(response.status_code, 422)
        response = self.client.post('/api/verificacao-email/confirmar', json={**address, 'code': code})
        self.assertEqual(response.status_code, 422)
        self.assertIn('limite', response.json['error'])

    def test_expired_code_is_rejected_and_replaced(self):
        address = self.address('expired')
        code = self.send_code(address)
        with transaction() as cursor:
            cursor.execute('''
                UPDATE email_verifications SET sent_at = now() - interval '11 minutes',
                    expires_at = now() - interval '1 minute' WHERE email = %s
            ''', (address['email'],))
        self.assertEqual(self.client.post('/api/verificacao-email/confirmar', json={**address, 'code': code}).status_code, 422)
        self.confirm_code(address)

    def test_verified_registration_saves_cpf_and_sends_welcome_once(self):
        address = self.address('registered')
        self.confirm_code(address)
        other_address = self.address('substituted')
        self.assertEqual(self.client.post('/api/matriculas', json={**self.data, **other_address}).status_code, 422)
        for invalid_cpf in ('529.982.247-26', '11111111111', '529.982.247-ab', ''):
            response = self.client.post('/api/matriculas', json={**self.data, **address, 'cpf': invalid_cpf})
            self.assertEqual(response.status_code, 400)
        result = self.client.post('/api/matriculas', json={**self.data, **address})
        self.assertEqual(result.status_code, 201, result.json)
        self.assertTrue(result.json['welcomeEmailSent'])
        self.assertNotIn('cpf', result.json['account'])
        destination, subject, body = self.outbox[-1]
        self.assertEqual(destination, address['email'])
        self.assertIn('Boas-vindas', subject)
        for detail in ('Mensal', 'Un- Florianópolis', 'R$ 107,91', '/login.html', 'pendente'):
            self.assertIn(detail, body)
        for secret in (self.data['cpf'], '52998224725', self.data['password']):
            self.assertNotIn(secret, body)
        with transaction() as cursor:
            cursor.execute('''
                SELECT s.cpf, a.email_verified_at, w.sent_at
                FROM students s JOIN web_accounts a ON a.student_id = s.id
                JOIN welcome_emails w ON w.account_id = a.id WHERE a.email = %s
            ''', (address['email'],))
            stored = cursor.fetchone()
            self.assertEqual(stored[0], '52998224725')
            self.assertIsNotNone(stored[1])
            self.assertIsNotNone(stored[2])
        self.client.post('/api/sair', json={})
        self.assertEqual(self.client.post('/api/matriculas', json={**self.data, **address}).status_code, 422)
        login = self.client.post('/api/sessao', json={**address, 'password': self.data['password'], 'role': 'aluno'})
        self.assertEqual(login.status_code, 200)
        self.assertEqual(len(self.outbox), 2)
        self.client.post('/api/sair', json={})
        duplicate_address = self.address('duplicate-cpf')
        self.confirm_code(duplicate_address)
        result = self.client.post('/api/matriculas', json={**self.data, **duplicate_address, 'cpf': '52998224725'})
        self.assertEqual(result.status_code, 409)

    def test_smtp_failure_preserves_registration_and_queues_welcome(self):
        address = self.address('mail-retry')
        self.confirm_code(address)
        with patch('server.send_email', side_effect=OSError()):
            result = self.client.post('/api/matriculas', json={**self.data, **address, 'cpf': '111.444.777-35'})
        self.assertEqual(result.status_code, 201, result.json)
        self.assertFalse(result.json['welcomeEmailSent'])
        retry = app.test_cli_runner().invoke(args=['reenviar-boas-vindas'])
        self.assertEqual(retry.exit_code, 0, retry.output)
        self.assertEqual(self.outbox[-1][0], address['email'])
        self.assertIn('Boas-vindas', self.outbox[-1][1])


if __name__ == '__main__':
    unittest.main()
