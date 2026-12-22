"""Course read queries, always limited to the user's own company (spec 06 §4)."""
from django.db.models import Q

from courses.models import Course

# ?sort= values the list accepts (spec 06 §7); '-' means descending.
SORT_FIELDS = {'code', 'name', 'start_date', 'end_date', 'status', 'created_at'}
DEFAULT_SORT = '-start_date'


def list_courses(user, *, status=None, search=None, sort=None):
    courses = Course.objects.filter(company=user.company)
    if status:
        courses = courses.filter(status=status)
    if search:
        courses = courses.filter(Q(code__icontains=search) | Q(catalog_code__icontains=search)
                                 | Q(name__icontains=search))
    sort = sort if sort and sort.lstrip('-') in SORT_FIELDS else DEFAULT_SORT
    # code as tie-breaker: a stable order for pagination.
    return courses.order_by(sort, 'code')


def get_course(user, course_id):
    """The course, or None if it doesn't exist in the user's company (no information leak)."""
    return Course.objects.filter(company=user.company, pk=course_id).first()
