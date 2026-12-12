function handler(event) {
    var request = event.request;
    var uri = request.uri;
    var method = request.method;
    if (uri.indexOf("/api/") === 0) {
        var path = uri.slice(4);
        var allowed =
            (method === "GET" && /^\/(public\/jobs(\/[A-Za-z0-9_-]+)?|auth\/(login|callback))$/.test(path)) ||
            (method === "POST" && /^\/public\/applications(\/[0-9]+\/(upload-url|confirm-upload))?$/.test(path));
        var recruiter =
            (method === "GET" && /^\/(auth\/(me|csrf)|dashboard\/stats|jobs(\/[A-Za-z0-9_-]+\/applications)?|applications\/[0-9]+(\/resume-url)?)$/.test(path)) ||
            (method === "POST" && /^\/(auth\/logout|jobs|resumes\/upload|candidates\/search|applications\/[0-9]+\/evaluate)$/.test(path)) ||
            (method === "PUT" && /^\/applications\/[0-9]+\/decision$/.test(path));
        if (!allowed && !recruiter) {
            return { statusCode: 404, statusDescription: "Not Found" };
        }
        if (recruiter && !request.cookies.resume_session) {
            return { statusCode: 401, statusDescription: "Unauthorized" };
        }
        request.uri = path;
    } else if (uri === "/candidate" || uri.indexOf("/candidate/") === 0) {
        if (uri.indexOf("/candidate/assets/") !== 0 && uri !== "/candidate/index.html") {
            request.uri = "/candidate/index.html";
        }
    } else if (uri === "/" || uri.split("/").pop().indexOf(".") === -1) {
        request.uri = "/index.html";
    }
    return request;
}
