#!/usr/bin/env python3
"""
PDF 파일명 일괄 변경 스크립트
- 한 장짜리 PDF만 대상 (여러 장 PDF는 건너뜀)
- PDF 내부에서 이름, 휴대폰번호를 추출
- 파일명을 "이름_휴대폰번호_원래파일명" 형식으로 변경
"""

import re
import os
import sys
from pathlib import Path
from typing import Optional

try:
    import pdfplumber
except ImportError:
    print("pdfplumber가 필요합니다. 설치: pip install pdfplumber")
    sys.exit(1)


def get_pdf_page_count(pdf_path: str) -> int:
    """PDF 페이지 수 반환."""
    with pdfplumber.open(pdf_path) as pdf:
        return len(pdf.pages)


def extract_text_from_pdf(pdf_path: str) -> str:
    """PDF에서 전체 텍스트 추출."""
    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text_parts.append(t)
    return "\n".join(text_parts)


def find_name(text: str) -> Optional[str]:
    """
    텍스트에서 이름 추출.
    '이름', '성명', '성함' 등 레이블 뒤의 한글 이름(2~4자)을 찾음.
    """
    # 레이블 패턴: 이름/성명/성함 등 뒤에 오는 한글 이름
    patterns = [
        r"(?:이름|성명|성함)\s*[:\s]*([가-힣]{2,4})\b",
        r"(?:이름|성명|성함)\s*[:\s]*([가-힣]{2,4})(?:\s|$)",
        r"([가-힣]{2,4})\s*(?:생년월일|생일)",  # 이름 다음에 생년월일이 오는 경우
    ]
    for pattern in patterns:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            name = m.group(1).strip()
            if 2 <= len(name) <= 4 and name not in ("생년월일", "휴대폰", "연락처"):
                return name
    return None


def find_phone(text: str) -> Optional[str]:
    """
    텍스트에서 휴대폰 번호 추출 (010-xxxx-xxxx 형식 우선).
    """
    # 010 포함 휴대폰 번호 (하이픈 유무)
    patterns = [
        r"(?:휴대폰|휴대폰번호|연락처|전화)\s*[:\s]*(010[- ]?\d{4}[- ]?\d{4})",
        r"(010[- ]?\d{4}[- ]?\d{4})",
    ]
    for pattern in patterns:
        m = re.search(pattern, text)
        if m:
            raw = m.group(1)
            digits = re.sub(r"\D", "", raw)
            if len(digits) == 11 and digits.startswith("010"):
                # 010-xxxx-xxxx 형식으로 반환
                return f"{digits[:3]}-{digits[3:7]}-{digits[7:]}"
    return None


def safe_filename(s: str) -> str:
    """파일명에 사용할 수 없는 문자 제거."""
    return re.sub(r'[<> :"/\|?*]', "", s).strip() or "unknown"


def rename_pdfs(
    directory: str = ".",
    dry_run: bool = True,
    extension: str = ".pdf",
) -> None:
    """
    디렉터리 내 한 장짜리 PDF만 스캔하고, 이름/휴대폰 추출 후 파일명 변경.

    directory: PDF가 있는 폴더 경로
    dry_run: True면 실제 변경 없이 예정만 출력
    extension: 대상 확장자 (기본 .pdf)
    """
    dir_path = Path(directory).resolve()
    if not dir_path.is_dir():
        print(f"오류: 디렉터리가 없습니다. {dir_path}")
        return

    pdf_files = list(dir_path.glob(f"*{extension}"))
    if not pdf_files:
        print(f"'{directory}'에 {extension} 파일이 없습니다.")
        return

    mode = "[예행연습 - 실제 변경 안 함]" if dry_run else "[실제 변경]"
    print(f"{mode} 대상 파일 수: {len(pdf_files)}\n")

    for pdf_path in pdf_files:
        if not pdf_path.is_file():
            continue
        try:
            page_count = get_pdf_page_count(str(pdf_path))
            if page_count != 1:
                print(f"  건너뜀 (한 장 아님, {page_count}장): {pdf_path.name}")
                continue
            text = extract_text_from_pdf(str(pdf_path))
        except Exception as e:
            print(f"  건너뜀 (읽기 실패): {pdf_path.name} - {e}")
            continue

        name = find_name(text)
        phone = find_phone(text)
        original_name = pdf_path.name
        base_original = pdf_path.stem

        if not name:
            print(f"  건너뜀 (이름 없음): {original_name}")
            continue
        if not phone:
            print(f"  건너뜀 (휴대폰 없음): {original_name}")
            continue

        new_name = f"{safe_filename(name)}_{phone}_{original_name}"
        new_path = pdf_path.parent / new_name

        if new_path == pdf_path:
            print(f"  변경 없음: {original_name}")
            continue
        if new_path.exists():
            print(f"  건너뜀 (이미 존재): {new_name}")
            continue

        print(f"  {original_name}")
        print(f"    -> {new_name}")

        if not dry_run:
            pdf_path.rename(new_path)
            print("    완료.")

    if dry_run:
        print("\n실제로 변경하려면 같은 명령 뒤에 -y 옵션을 붙여 실행하세요.")


def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="PDF 파일명을 '이름_휴대폰번호_원래파일명' 형식으로 일괄 변경 (한 장짜리 PDF만 대상)",
        epilog="""
사용 예시:
  %(prog)s ./pdf폴더
    -> ./pdf폴더 안의 한 장짜리 PDF만 검사, 예행연습(실제 변경 없이 결과만 출력)

  %(prog)s /경로/TO/PDF -y
    -> 해당 폴더 PDF 파일명 실제 변경

  %(prog)s .
    -> 현재 폴더를 대상으로 예행연습
""",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "directory",
        help="PDF가 있는 폴더 경로 (필수)",
    )
    parser.add_argument(
        "-y", "--yes",
        action="store_true",
        help="예행연습 없이 바로 실제 변경",
    )

    def show_help_and_exit(msg: str = "") -> None:
        if msg:
            print(f"오류: {msg}\n", file=sys.stderr)
        parser.print_help()
        sys.exit(1)

    # 인자가 없거나 부족하면 HELP 출력 후 종료
    if len(sys.argv) == 1:
        show_help_and_exit("인자를 입력해 주세요.")

    try:
        args = parser.parse_args()
    except SystemExit:
        # --help 등 자체 처리하도록
        raise

    rename_pdfs(
        directory=args.directory,
        dry_run=not args.yes,
    )


if __name__ == "__main__":
    main()
