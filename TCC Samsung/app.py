from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import mysql.connector
from mysql.connector import Error
import google.generativeai as genai
import re

app = Flask(__name__)
app.secret_key = 'entrada'

# Configuração do banco de dados
def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host='localhost',
            user='root',
            password='feijaozinho',
            database='projeto_sic_education'
        )
        return connection
    except Error as e:
        print(f"Erro ao conectar ao MySQL: {e}")
        return None

genai.configure(api_key="AIzaSyDrVSgiQ3-fRfYOlgRLl2YBuQm7HdthqS8")  

model = genai.GenerativeModel('gemini-1.5-flash')  # Certifique-se de que este nome está correto


# Verifica se a pergunta contém alternativas
def verificar_alternativas(pergunta):
    padrao = re.compile(r'\b[a-zA-Z]\)')
    return bool(padrao.search(pergunta))

# Página inicial
@app.route('/')
def home():
    return render_template('home.html')

# Cadastro de aluno
@app.route('/cadastro', methods=['GET', 'POST'])
def cadastro():
    if request.method == 'POST':
        fname = request.form['fname']
        idade = request.form['idade']
        email = request.form['email']
        senha = request.form['senha']
        
        connection = get_db_connection()
        if connection is None:
            flash("Erro ao conectar ao banco de dados.")
            return redirect(url_for('cadastro'))

        try:
            cursor = connection.cursor()
            cursor.execute(
                'INSERT INTO alunos (fname, idade, email, senha) VALUES (%s, %s, %s, %s)',
                (fname, idade, email, senha)
            )
            connection.commit()
            flash('Cadastro realizado com sucesso!')
            return redirect(url_for('entrada_aluno'))
        except mysql.connector.Error as e:
            print(f"Erro na consulta: {e}")
            flash("Erro ao tentar registrar. Tente novamente.")
        finally:
            cursor.close()
            connection.close()

    return render_template('cadastrodoaluno.html')

# Login de aluno
@app.route('/entrada_aluno', methods=['GET', 'POST'])
def entrada_aluno():
    if request.method == 'POST':
        email = request.form.get('email')
        senha = request.form.get('senha')

        connection = get_db_connection()
        if connection is None:
            flash("Erro ao conectar ao banco de dados.")
            return redirect(url_for('entrada_aluno'))

        try:
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                'SELECT fname, email FROM alunos WHERE email = %s AND senha = %s', (email, senha)
            )
            user = cursor.fetchone()

            if user:
                session['fname'] = user['fname']
                session['email'] = user['email']
                return redirect(url_for('faca_sua_pergunta'))
            else:
                flash("Email ou senha incorretos.")
        except mysql.connector.Error as e:
            print(f"Erro: {e}")
            flash("Erro ao acessar os dados.")
        finally:
            cursor.close()
            connection.close()

    return render_template('entradaaluno.html')

@app.route('/façasuapergunta', methods=['GET', 'POST'])
def faca_sua_pergunta():
    # Verifica se o usuário está logado
    if 'fname' not in session or 'email' not in session:
        flash("Você precisa estar logado para acessar essa página.")
        return redirect(url_for('entrada_aluno'))

    # Obtém informações do usuário da sessão
    fname = session.get('fname')
    email = session.get('email')

    if request.method == 'POST':
        # Obtém o texto da pergunta do formulário
        pergunta_texto = request.form.get('pergunta')

        # Valida se a pergunta foi preenchida
        if not pergunta_texto:
            flash("Por favor, insira uma pergunta.")
            return redirect(url_for('faca_sua_pergunta'))

        # Estabelece conexão com o banco de dados
        connection = get_db_connection()
        if connection is None:
            flash("Erro ao conectar ao banco de dados.")
            return redirect(url_for('faca_sua_pergunta'))

        try:
            cursor = connection.cursor()
            
            # Insere a pergunta na tabela de perguntas
            cursor.execute(
                'INSERT INTO perguntas (pergunta, aluno, email) VALUES (%s, %s, %s)',
                (pergunta_texto, fname, email)
            )
            connection.commit()
            
            # Obtém o ID da pergunta recém-inserida
            pergunta_id = cursor.lastrowid  # Confirme se sua biblioteca suporta `lastrowid`

            # Define o prompt para gerar a resposta
            alternativas = verificar_alternativas(pergunta_texto)
            if alternativas:
                prompt = f"Pergunta: {pergunta_texto}. Responda com a alternativa correta e o texto correspondente."
            else:
                prompt = f"Pergunta: {pergunta_texto}. Responda de forma clara e inclua dicas de estudo."

            # Gera a resposta usando o modelo
            response = model.generate_content(prompt)
            if not response or not hasattr(response, 'text'):
                raise ValueError("Erro ao gerar resposta.")

            resposta = response.text.strip()

            # Insere a resposta no banco de dados
            cursor.execute(
                'INSERT INTO respostas (pergunta_id, resposta) VALUES (%s, %s)',
                (pergunta_id, resposta)
            )
            connection.commit()

            # Atualiza o status da pergunta para "respondida"
            cursor.execute(
                'UPDATE perguntas SET status = "respondida" WHERE id = %s',
                (pergunta_id,)
            )
            connection.commit()

            flash("Pergunta enviada e respondida com sucesso!")
            
            # Redireciona para a página de resposta
            return redirect(url_for('resposta', pergunta_id=pergunta_id))

        except Exception as e:
            # Registra e exibe qualquer erro
            print(f"Erro ao salvar pergunta ou resposta: {e}")
            flash("Erro ao salvar sua pergunta ou resposta.")
        finally:
            # Garante que o cursor e a conexão sejam fechados
            cursor.close()
            connection.close()

    # Renderiza o formulário para enviar perguntas
    return render_template('pergunta.html', fname=fname,email=email)



@app.route("/excluir_pergunta/<int:pergunta_id>", methods=["GET", "POST"])
def excluir_pergunta(pergunta_id):
    """Rota para excluir uma pergunta do banco de dados."""
    try:
        # Conectando ao banco de dados
        connection = get_db_connection()  # Certifique-se de que a função de conexão está correta
        cursor = connection.cursor()
        
        # Verificando se a pergunta existe no banco de dados
        cursor.execute('SELECT * FROM perguntas WHERE id = %s', (pergunta_id,))
        pergunta = cursor.fetchone()  # Obtém a pergunta pelo ID

        if pergunta:  # Se a pergunta existir
            # Excluindo a pergunta do banco de dados
            cursor.execute('DELETE FROM perguntas WHERE id = %s', (pergunta_id,))
            connection.commit()  # Comita a transação no banco de dados
            flash(f"Pergunta {pergunta_id} excluída com sucesso!", "success")
        else:
            flash(f"Pergunta {pergunta_id} não encontrada.", "error")
    except mysql.connector.Error as e:
        print(f"Erro na exclusão: {e}")
        flash("Erro ao excluir pergunta.")
    finally:
        cursor.close()
        connection.close()

    return redirect(url_for('controle'))  # Redireciona de volta para a página de controle

@app.route('/resposta/<int:pergunta_id>', methods=['GET'])
def resposta(pergunta_id):
    # Estabelece conexão com o banco de dados
    connection = get_db_connection()

    try:
        cursor = connection.cursor(dictionary=True)  # Usa cursor com dicionário para acesso por nome de coluna

        # Recupera a pergunta com base no ID
        cursor.execute(""" 
            SELECT p.pergunta, p.aluno as fname, p.email 
            FROM perguntas p 
            WHERE p.id = %s
        """, (pergunta_id,))

        resultado = cursor.fetchone()

        if resultado:
            pergunta = resultado['pergunta']
            fname = resultado['fname']
            email = resultado['email']

            # Verifica alternativas ou gera um prompt para gerar resposta
            alternativas = verificar_alternativas(pergunta)
            if alternativas:
                prompt = f"Pergunta: {pergunta}. Responda com a alternativa correta e o texto correspondente."
            else:
                prompt = f"Pergunta: {pergunta}. Responda de forma clara e inclua dicas de estudo."

            # Gera a resposta usando o modelo
            response = model.generate_content(prompt)
            if not response or not hasattr(response, 'text'):
                raise ValueError("Erro ao gerar resposta.")

            resposta_gerada = response.text.strip()

            # Insere a resposta no banco de dados
            cursor.execute(
                'INSERT INTO respostas (pergunta_id, resposta) VALUES (%s, %s)',
                (pergunta_id, resposta_gerada)
            )
            connection.commit()

        else:
            flash("Pergunta não encontrada.")
            return redirect(url_for('faca_sua_pergunta'))

        # Renderiza a página de resposta com os dados
        return render_template('resposta.html', pergunta=pergunta, resposta=resposta_gerada, fname=fname)

    except Exception as e:
        print(f"Erro ao processar a pergunta e gerar a resposta: {e}")
        flash("Erro ao processar a pergunta e resposta.")
        return redirect(url_for('faca_sua_pergunta'))

    finally:
        # Fecha os recursos do banco
        if cursor:
            cursor.close()
        if connection:
            connection.close()

@app.route('/controle')
def controle():
    name = session.get('name')
    email_tutor = session.get('email_tutor')

    # Verifica se o tutor está logado
    if not name or not email_tutor:
        flash("Você precisa estar logado para acessar essa página.")
        return redirect(url_for('entrada_tutor'))

    try:
        connection = get_db_connection()  # Certifique-se de que esta função está configurada corretamente
        cursor = connection.cursor(dictionary=True)
        
        # Consulta para recuperar perguntas e feedbacks associados
        cursor.execute('''
            SELECT 
                p.id AS pergunta_id, 
                p.pergunta AS texto, 
                p.status, 
                p.data_criacao, 
                p.aluno, 
                p.email, 
                f.estrelas, 
                f.comentario 
            FROM perguntas p
            LEFT JOIN feedback f ON p.id = f.pergunta_id
            ORDER BY p.data_criacao DESC
        ''')
        perguntas = cursor.fetchall()

    except mysql.connector.Error as e:
        print(f"Erro na consulta: {e}")
        flash("Erro ao recuperar dados das perguntas.")
        perguntas = []
    finally:
        cursor.close()
        connection.close()

    # Renderiza a página de controle
    return render_template(
        'controledeperguntas.html', 
        perguntas=perguntas, 
        name=name, 
        email_tutor=email_tutor
    )


# Rota para fazer logout
@app.route('/logout')
def logout():
    session.clear()
    flash("Você saiu da sua conta.")
    return redirect(url_for('home'))
@app.route('/cadastro_professor', methods=['GET', 'POST'])
def cadastro_professor():
    if request.method == 'POST':
        # Captura os dados do formulário
        name = request.form.get('name')  # Nome de usuário
        idade_tutor = request.form.get('idade')  # Idade
        email_tutor = request.form.get('email')  # E-mail
        senha_tutor = request.form.get('senha')  # Senha
        instituicao = request.form.get('instituicao')  # Instituição
        tipo_usuario = request.form.get('tipo_usuario')  # Tipo de usuário

        # Verificação de preenchimento dos campos
        if not all([name, idade_tutor, email_tutor, senha_tutor, instituicao, tipo_usuario]):
            flash("Por favor, preencha todos os campos.")
            return redirect(url_for('cadastro_professor'))

        # Conecta ao banco de dados
        connection = get_db_connection()
        if connection is None:
            flash("Erro ao conectar ao banco de dados. Tente novamente mais tarde.")
            return redirect(url_for('cadastro_professor'))

        try:
            # Insere os dados no banco
            cursor = connection.cursor()
            cursor.execute('''
                INSERT INTO professor (name, idade_tutor, email_tutor, senha_tutor, instituicao, tipo_usuario) 
                VALUES (%s, %s, %s, %s, %s, %s)
            ''', (name, idade_tutor, email_tutor, senha_tutor, instituicao, tipo_usuario))
            connection.commit()

            flash("Cadastro realizado com sucesso!")
            return redirect(url_for('entrada_tutor'))
        except mysql.connector.Error as e:
            print(f"Erro ao cadastrar no banco: {e}")
            flash("Erro ao tentar realizar o cadastro. Tente novamente.")
        finally:
            if 'cursor' in locals():
                cursor.close()
            connection.close()

    return render_template('telacadastroprofessor.html')  # Altere para o nome correto do template

@app.route('/entrada_tutor', methods=['GET', 'POST'])
def entrada_tutor():
    if request.method == 'POST':
        # Captura os dados do formulário
        email_tutor = request.form.get('email_tutor')  # E-mail
        senha_tutor = request.form.get('senha_tutor')  # Senha

        # Verificação de preenchimento dos campos
        if not email_tutor or not senha_tutor:
            flash("Por favor, preencha todos os campos.")
            return redirect(url_for('entrada_tutor'))

        # Conecta ao banco de dados
        connection = get_db_connection()
        if connection is None:
            flash("Erro ao conectar ao banco de dados. Tente novamente mais tarde.")
            return redirect(url_for('entrada_tutor'))

        try:
            # Consulta no banco para verificar o tutor
            cursor = connection.cursor(dictionary=True)
            cursor.execute('''
                SELECT name, email_tutor 
                FROM professor 
                WHERE email_tutor = %s AND senha_tutor = %s AND tipo_usuario = 'professor'
            ''', (email_tutor, senha_tutor))
            tutor = cursor.fetchone()

            if tutor:
                # Armazena informações do tutor na sessão
                session['name'] = tutor['name']
                session['email_tutor'] = tutor['email_tutor']
                flash(f"Bem-vindo(a), {tutor['name']}!")
                return redirect(url_for('controle'))  # Altere para a página principal desejada
            else:
                flash("Email ou senha incorretos.")
                return redirect(url_for('entrada_tutor'))
        except mysql.connector.Error as e:
            print(f"Erro ao consultar o banco: {e}")
            flash("Erro ao acessar os dados. Tente novamente.")
        finally:
            cursor.close()
            connection.close()

    return render_template('entrada do tutor.html')  # Altere para o nome correto do template
@app.route('/logout2')
def logout2():
    # Limpa todos os dados da sessão
    session.clear()

    # Adiciona uma mensagem de flash para informar ao usuário que ele foi desconectado
    flash("Você foi desconectado com sucesso.")

    # Redireciona para a página de login ou qualquer outra página que desejar
    return redirect(url_for('entrada_tutor'))  # 'entrada_tutor' é a rota para o login
@app.route('/pergunta/<int:pergunta_id>', methods=['GET'])
def responder_pergunta(pergunta_id):
    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute('SELECT id, pergunta AS texto, status, aluno, email FROM perguntas WHERE id = %s', (pergunta_id,))
        pergunta = cursor.fetchone()

        if not pergunta:
            return "Pergunta não encontrada", 404

        name = "Visitante"
        email_tutor = "Não fornecido"
        fname = pergunta['aluno'] if pergunta['aluno'] else 'Aluno Desconhecido'

        alternativas = verificar_alternativas(pergunta['texto'])
        if alternativas:
            prompt = f"Pergunta: {pergunta['texto']}. Responda com a alternativa correta e o texto correspondente."
        else:
            prompt = f"Pergunta: {pergunta['texto']}. Responda de forma clara e inclua dicas de estudo."

        response = model.generate_content(prompt)
        if not response or not hasattr(response, 'text'):
            raise ValueError("Erro ao gerar resposta.")

        resposta_gerada = response.text.strip()

    except mysql.connector.Error as e:
        print(f"Erro de banco de dados: {e}")
        return "Erro ao recuperar a pergunta", 500
    except Exception as e:
        print(f"Erro geral: {e}")
        return "Erro ao gerar a resposta", 500
    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()

    return render_template('resposta1.html', 
                           pergunta=pergunta, 
                           name=name, 
                           email_tutor=email_tutor, 
                           fname=fname, 
                           resposta=resposta_gerada)


@app.route('/avaliar_resposta', methods=['POST'])
def avaliar_resposta():
    try:
        # Recebe os dados enviados pelo cliente
        data = request.get_json()
        pergunta_id = data['pergunta_id']
        resultado = data['resultado']

        # Conectar ao banco de dados
        connection = get_db_connection()
        cursor = connection.cursor()

        # Inserir a avaliação na tabela resposta_avaliacoes
        cursor.execute(''' 
            INSERT INTO resposta_avaliacoes (resposta_id, avaliacao)
            VALUES (
                (SELECT id FROM respostas WHERE pergunta_id = %s LIMIT 1), 
                %s
            )
        ''', (pergunta_id, resultado))

        connection.commit()

        # Retornar sucesso
        return jsonify({"success": True})

    except Exception as e:
        print(f"Erro ao processar avaliação: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

    finally:
        if cursor:
            cursor.close()
        if connection:
            connection.close()
@app.route('/feedback/<int:pergunta_id>', methods=['GET', 'POST'])
def feedback(pergunta_id):
    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Recuperando dados da sessão: tutor ou aluno
        email_tutor = session.get('email_tutor')
        name = session.get('name')  # Nome do tutor
        email = session.get('email')
        fname = session.get('fname')  # Nome do aluno

        # Se não há tutor nem aluno na sessão, redireciona
        if not  email :
            flash("Você precisa estar logado para acessar esta página.")
            return redirect(url_for('entrada_aluno'))  # ou 'entrada_tutor', conforme a página de login

        # Se for tutor, usa os dados do tutor
        email = email_tutor if email_tutor else email
        name = name if name else fname

        if request.method == 'POST':
            feedback_text = request.form.get('comentario')
            estrelas = request.form.get('estrelas')

            # Verifica se os dados estão completos
            if not feedback_text.strip() or not estrelas:
                return render_template('feedback.html', success=False,
                                       error="Comentário ou classificação inválidos.",
                                       pergunta_id=pergunta_id, name=name, email_tutor=email_tutor,
                                       fname=fname, email=email)

            # Realiza a inserção no banco de dados
            query = """
                INSERT INTO feedback (comentario, pergunta_id, email, name, estrelas)
                VALUES (%s, %s, %s, %s, %s)
            """
            values = (feedback_text, pergunta_id, email, name, estrelas)
            cursor.execute(query, values)
            connection.commit()

            # Após enviar o feedback, exibe mensagem de sucesso
            return render_template('feedback.html', success=True, pergunta_id=pergunta_id,
                                   name=name, email=email, fname=fname)

        return render_template('feedback.html', success=None, pergunta_id=pergunta_id,
                               name=name, email=email, fname=fname)

    except Error as e:
        print("Erro no banco de dados:", str(e))
        return render_template('feedback.html', success=False,
                               error=f"Erro no banco de dados: {str(e)}",
                               pergunta_id=pergunta_id, name=name, email=email,
                               fname=fname), 500

    finally:
        if 'cursor' in locals() and cursor:
            cursor.close()
        if 'connection' in locals() and connection:
            connection.close()


if __name__ == '__main__':
    app.run(debug=True)
