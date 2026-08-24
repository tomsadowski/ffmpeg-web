  
document.addEventListener('DOMContentLoaded', async () => {

    const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

    isReady = ready;
    let attempts = 0;
    while (attempts < 60) {
        attempts++;
        const response = await fetch(statusUrl);
        const data = await response.json();
        if (data.ready) {
            console.log(data);
            window.location.href = downloadUrl;
            break;
        }
        console.log(data);
        await delay(1000);
    }
});
