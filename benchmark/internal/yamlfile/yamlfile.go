// Package yamlfile loads and validates the scenario and validation YAML files.
package yamlfile

import (
	"bytes"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"

	"github.com/go-playground/validator/v10"
	"github.com/goccy/go-yaml"
)

var idPattern = regexp.MustCompile(`^[a-z0-9]+(?:-[a-z0-9]+)*$`)

// Validatable runs cross-field validation after decoding.
type Validatable interface {
	Validate() error
}

// Load decodes one strict YAML document, validates it and returns the file's
// absolute directory for resolving relative paths.
func Load[T Validatable](path string, kind string) (T, string, error) {
	var zero T
	absolutePath, err := filepath.Abs(path)
	if err != nil {
		return zero, "", fmt.Errorf("resolve %s %q: %w", kind, path, err)
	}

	data, err := os.ReadFile(absolutePath)
	if err != nil {
		return zero, "", fmt.Errorf("read %s %q: %w", kind, path, err)
	}

	value, err := Parse[T](data, kind)
	if err != nil {
		return zero, "", fmt.Errorf("load %s %q: %w", kind, path, err)
	}
	return value, filepath.Dir(absolutePath), nil
}

func Parse[T Validatable](data []byte, kind string) (T, error) {
	var zero T
	decoder := yaml.NewDecoder(bytes.NewReader(data), yaml.DisallowUnknownField())

	var value T
	if err := decoder.Decode(&value); err != nil {
		return zero, formatYAMLError(kind, err)
	}

	var extraDocument any
	if err := decoder.Decode(&extraDocument); err == nil {
		return zero, fmt.Errorf("%s YAML must contain exactly one document", kind)
	} else if !errors.Is(err, io.EOF) {
		return zero, formatYAMLError(kind, err)
	}

	if err := value.Validate(); err != nil {
		return zero, err
	}
	return value, nil
}

func Discover(root string, baseName string) ([]string, error) {
	paths := make([]string, 0)
	err := filepath.WalkDir(root, func(path string, entry os.DirEntry, err error) error {
		if err != nil {
			return fmt.Errorf("scan %s directory %q: %w", baseName, root, err)
		}
		if entry.IsDir() || !isNamedYAMLFile(entry.Name(), baseName) {
			return nil
		}
		paths = append(paths, path)
		return nil
	})
	if err != nil {
		return nil, err
	}
	slices.Sort(paths)
	return paths, nil
}

func isNamedYAMLFile(name string, baseName string) bool {
	extension := filepath.Ext(name)
	return strings.TrimSuffix(name, extension) == baseName && isYAMLExtension(extension)
}

func isYAMLExtension(extension string) bool {
	return extension == ".yaml" || extension == ".yml"
}

func LoadInputs[T any](
	inputs []string,
	kind string,
	discover func(dir string) ([]string, error),
	load func(path string) (T, error),
	appendResult func(value T, path string) error,
) error {
	if len(inputs) == 0 {
		return fmt.Errorf("at least one %s path is required", kind)
	}

	for _, input := range inputs {
		info, err := os.Stat(input)
		if err != nil {
			return fmt.Errorf("inspect %s path %q: %w", kind, input, err)
		}

		if !info.IsDir() {
			value, err := load(input)
			if err != nil {
				return err
			}
			if err := appendResult(value, input); err != nil {
				return err
			}
			continue
		}

		paths, err := discover(input)
		if err != nil {
			return err
		}
		for _, path := range paths {
			value, err := load(path)
			if err != nil {
				return err
			}
			if err := appendResult(value, path); err != nil {
				return err
			}
		}
	}
	return nil
}

// NewValidator registers "notblank" and the kebab-case ID check as idTag.
func NewValidator(idTag string) *validator.Validate {
	validate := validator.New(validator.WithRequiredStructEnabled())
	if err := validate.RegisterValidation("notblank", func(field validator.FieldLevel) bool {
		return strings.TrimSpace(field.Field().String()) != ""
	}); err != nil {
		panic(fmt.Sprintf("register notblank validator for %s: %v", idTag, err))
	}
	if err := validate.RegisterValidation(idTag, func(field validator.FieldLevel) bool {
		return idPattern.MatchString(field.Field().String())
	}); err != nil {
		panic(fmt.Sprintf("register %s validator: %v", idTag, err))
	}
	return validate
}

// FormatValidationError lists every failed field in one error.
func FormatValidationError(kind string, err error) error {
	var validationErrors validator.ValidationErrors
	if !errors.As(err, &validationErrors) {
		return err
	}

	messages := make([]string, 0, len(validationErrors))
	for _, validationError := range validationErrors {
		messages = append(messages, fmt.Sprintf("%s failed %s validation", validationError.Namespace(), validationError.Tag()))
	}
	return fmt.Errorf("invalid %s: %s", kind, strings.Join(messages, "; "))
}

func formatYAMLError(kind string, err error) error {
	return fmt.Errorf("invalid %s YAML: %s", kind, yaml.FormatError(err, false, true))
}
