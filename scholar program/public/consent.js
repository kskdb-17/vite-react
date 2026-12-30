(function(){
  const CLE="consentement";let c=null;
  try{c=localStorage.getItem(CLE)}catch(e){}
  const mesurer=()=>{fetch("/mesure",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({page:location.pathname})}).catch(()=>{})};
  const choix=document.getElementById("choix");
  if(choix)choix.onclick=()=>{try{localStorage.removeItem(CLE)}catch(e){}location.reload()};
  if(c==="oui")return mesurer();
  if(c)return;
  const b=document.createElement("aside");
  b.innerHTML='<p>Acceptez-vous la mesure d’audience anonyme ? Aucun cookie publicitaire. <a href="/confidentialite">En savoir plus</a></p><button type="button">Accepter</button> <button type="button">Refuser</button>';
  b.querySelectorAll("button").forEach((x,i)=>x.onclick=()=>{try{localStorage.setItem(CLE,i?"non":"oui")}catch(e){}if(!i)mesurer();b.remove()});
  document.body.prepend(b);
})();
