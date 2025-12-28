# Contributing to Multi-Vectorizer

First off, thank you for considering contributing to Multi-Vectorizer! It's people like you that make this tool better for everyone.

## 📋 Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [How Can I Contribute?](#how-can-i-contribute)
- [Development Setup](#development-setup)
- [Style Guidelines](#style-guidelines)
- [Commit Messages](#commit-messages)
- [Pull Request Process](#pull-request-process)

---

## 📜 Code of Conduct

This project and everyone participating in it is governed by our commitment to providing a welcoming and inclusive environment. By participating, you are expected to uphold this commitment.

---

## 🚀 Getting Started

### Prerequisites

- Python 3.12+
- Git
- (Optional) CUDA-capable GPU for AI features

### Fork & Clone

1. Fork the repository on GitHub
2. Clone your fork locally:
   ```bash
   git clone https://github.com/YOUR-USERNAME/Multi-Vectorizer.git
   cd Multi-Vectorizer
   ```
3. Add the upstream remote:
   ```bash
   git remote add upstream https://github.com/przemeknowak781/Multi-Vectorizer.git
   ```

---

## 🤔 How Can I Contribute?

### 🐛 Reporting Bugs

Before creating bug reports, please check existing issues. When creating a bug report, include:

- **Clear, descriptive title**
- **Steps to reproduce** the behavior
- **Expected vs actual** behavior
- **Screenshots** if applicable
- **System information** (OS, Python version, GPU if relevant)

### 💡 Suggesting Enhancements

Enhancement suggestions are welcome! Please include:

- **Use case** - why this enhancement would be useful
- **Possible implementation** - if you have ideas
- **Examples** - screenshots, mockups, or code samples

### 🔧 Pull Requests

PRs are the best way to propose changes:

1. Create a branch for your feature/fix
2. Make your changes
3. Add/update tests as needed
4. Ensure tests pass
5. Submit your PR

---

## 💻 Development Setup

```bash
# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/Mac

# Install in editable mode with dev dependencies
pip install -e .
pip install pytest black isort

# Run tests
python -m pytest tests/ -v
```

---

## 🎨 Style Guidelines

### Python Code Style

- Follow **PEP 8** conventions
- Use **type hints** where practical
- Document functions with **docstrings**
- Maximum line length: **100 characters**

### Code Formatting

```bash
# Format code with Black
black icongenerator/ tests/

# Sort imports
isort icongenerator/ tests/
```

### Documentation

- Update README.md for user-facing changes
- Add docstrings to new functions/classes
- Include code examples where helpful

---

## 💬 Commit Messages

Follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:

```
<type>(<scope>): <description>

[optional body]
[optional footer]
```

### Types

| Type | Description |
|------|-------------|
| `feat` | New feature |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `style` | Formatting, no code change |
| `refactor` | Code restructuring |
| `test` | Adding/updating tests |
| `chore` | Maintenance tasks |

### Examples

```
feat(pipeline): add support for JPEG output
fix(upscaler): handle non-square images correctly
docs(readme): add installation instructions for Linux
```

---

## 📤 Pull Request Process

1. **Update documentation** - README, docstrings, etc.
2. **Add tests** for new functionality
3. **Run full test suite** - ensure all tests pass
4. **Fill out the PR template** completely
5. **Link related issues** using `Closes #123`

### PR Review Criteria

- [ ] Code follows style guidelines
- [ ] Tests added/updated as needed
- [ ] Documentation updated
- [ ] Commits are well-structured
- [ ] No merge conflicts

---

## ❓ Questions?

Feel free to open an issue for any questions or discussions!

---

<div align="center">

**Thank you for contributing! 🎉**

</div>
