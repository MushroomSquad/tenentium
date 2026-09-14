// Package templates provides embedded filesystem access to template files.
package templates

import "embed"

//go:embed all:*
var FS embed.FS
