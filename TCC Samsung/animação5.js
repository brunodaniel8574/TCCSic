document.querySelector('.Correto').addEventListener('click', function() {
    this.classList.add('animate');
    setTimeout(() => {
        this.classList.remove('animate');
    }, 500); 
});