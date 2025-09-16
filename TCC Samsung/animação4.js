/*Animação Botão Entrar*/
document.querySelector('.TituloPagina').addEventListener('click', function() {
    // Adiciona a classe de animação
    this.classList.add('animate');

    // Remove a classe de animação após o término da animação para permitir reanimação
    setTimeout(() => {
        this.classList.remove('animate');
    }, 500); // Tempo da animação em milissegundos
});