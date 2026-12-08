from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from accounts.decorators import role_required
from accounts.models import User

from .forms import QuestionForm, ReplyForm
from .models import Question


@login_required
def question_list(request):
    query = request.GET.get("q", "").strip()[:200]
    status = request.GET.get("status", "")
    questions = Question.objects.select_related("author").annotate(reply_count=Count("replies", distinct=True))
    if query:
        questions = questions.filter(
            Q(title__icontains=query) | Q(body__icontains=query) | Q(replies__body__icontains=query)
        ).distinct()
    if status == "unanswered":
        questions = questions.filter(reply_count=0)
    questions = questions.order_by("-created_at", "-pk")
    page = Paginator(questions, 12).get_page(request.GET.get("page"))
    return render(request, "support/list.html", {"page_obj": page, "q": query, "status": status})


@role_required(User.Role.CUSTOMER)
@require_http_methods(["GET", "POST"])
def question_create(request):
    form = QuestionForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        question = form.save(commit=False)
        question.author = request.user
        question.save()
        messages.success(request, "Your question has been posted. A representative can reply here.")
        return redirect("support:detail", pk=question.pk)
    return render(request, "support/create.html", {"form": form})


@login_required
def question_detail(request, pk):
    question = get_object_or_404(Question.objects.select_related("author"), pk=pk)
    return render(request, "support/detail.html", {
        "question": question, "replies": question.replies.select_related("author"), "form": ReplyForm(),
    })


@role_required(User.Role.REP)
@require_POST
def reply(request, pk):
    question = get_object_or_404(Question.objects.select_related("author"), pk=pk)
    form = ReplyForm(request.POST)
    if form.is_valid():
        response = form.save(commit=False)
        response.author = request.user
        response.question = question
        response.save()
        messages.success(request, "Your reply has been posted.")
        return redirect("support:detail", pk=pk)
    return render(request, "support/detail.html", {
        "question": question, "replies": question.replies.select_related("author"), "form": form,
    }, status=400)
